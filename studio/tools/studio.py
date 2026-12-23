#!/usr/bin/env python3
"""Local, offline studio bookkeeping. Never renders, uploads, or grants approvals."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, re, shutil, sys, wave
from pathlib import Path
from urllib.parse import urlparse

GATES = ['research','script','assets','preview','render','qc','publish_youtube','publish_social']
ID_RE = re.compile(r's\d{2,}-a\d{2,}-e\d{2,}\Z')
DEFAULT_ROOT = Path(__file__).resolve().parents[2]

class StudioError(Exception): pass

def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def stamp(): return dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
def read_json(p):
    try: return json.loads(p.read_text(encoding='utf-8'))
    except (OSError,ValueError) as e: raise StudioError(f'Cannot read JSON {p}: {e}') from e

def write_new(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('x', encoding='utf-8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False);f.write('\n')

def safe(root, value):
    if not isinstance(value,str) or not value.strip(): raise StudioError('Path missing')
    p=Path(value)
    if p.is_absolute() or '..' in p.parts: raise StudioError(f'Use workspace-relative paths, not {value!r}')
    resolved=(root/p).resolve()
    if not resolved.is_relative_to(root.resolve()): raise StudioError(f'Path escapes workspace: {value!r}')
    return resolved

def manifest_path(root, episode):
    if not ID_RE.fullmatch(episode): raise StudioError('Use lowercase episode ID, e.g. s01-a01-e01')
    return safe(root, f'studio/episodes/{episode}.json')

def get_manifest(root, episode):
    p=manifest_path(root, episode); m=read_json(p); validate_manifest(m, episode); return p,m

def validate_manifest(m, episode):
    if not isinstance(m,dict) or m.get('id')!=episode or m.get('schema_version')!=1:
        raise StudioError('Manifest ID/schema mismatch')
    if not isinstance(m.get('revision'),int) or m['revision']<1:
        raise StudioError('Invalid revision')
    if not isinstance(m.get('chapters'),list) or not m['chapters']:
        raise StudioError('Manifest must contain ordered chapters')
    ids=[]
    for ch in m['chapters']:
        if not isinstance(ch,dict) or not ch.get('id') or not ch.get('title'):
            raise StudioError('Each chapter requires id and title')
        ids.append(ch['id'])
    if len(set(ids))!=len(ids): raise StudioError('Duplicate chapter IDs')
    if any(g not in m.get('gates',{}) for g in GATES): raise StudioError('Missing gate definitions')
    if any(not isinstance(m.get(k),dict) for k in ('artifacts','youtube','gates')): raise StudioError('Invalid manifest objects')

def source_status(root):
    result=[]; config=read_json(safe(root,'studio/config/sources.json'))
    for key in ('canon_rules','lore_archive'):
        entry=config.get(key,{})
        try:
            path=safe(root,entry.get('path'))
            present=path.is_file() or (key=='lore_archive' and path.is_dir() and any(path.iterdir()))
            placeholder=(key=='canon_rules' and present and 'copy the project\'s authoritative' in path.read_text(encoding='utf-8').lower())
            ok=bool(present and not placeholder and entry.get('status')=='reviewed' and entry.get('review_reference'))
            result.append({'source':key,'path':entry.get('path'),'present':present,'placeholder_detected':placeholder,'review_recorded':ok,'status':entry.get('status')})
        except (StudioError,OSError,UnicodeError) as e: result.append({'source':key,'review_recorded':False,'error':str(e)})
    return result

def gate_ok(m, name):
    record=m['gates'][name]
    return bool(isinstance(record,dict) and record.get('status')=='approved' and record.get('owner_reference') and record.get('artifact_reference') and record.get('recorded_at') and record.get('revision')==m['revision'])

def sha256(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def inspect(root,m):
    result=[];cursor=0.0;continuous=True; seen=set()
    for ch in m['chapters']:
        value=ch.get('narration_wav'); row={'chapter_id':ch['id'],'title':ch['title'],'file':value}
        try:
            p=safe(root,value)
            if p in seen: raise StudioError('Duplicate WAV path in ordered chapters; confirm unique intended inputs')
            seen.add(p)
            if not p.is_file(): raise StudioError('WAV not found')
            with wave.open(str(p),'rb') as wav:
                frames=wav.getnframes();rate=wav.getframerate();channels=wav.getnchannels();width=wav.getsampwidth();actual_bytes=0
                # Validate frame count, not merely header metadata.
                while block:=wav.readframes(65536): actual_bytes+=len(block)
            if frames<=0 or rate<=0 or channels<=0 or width<=0 or actual_bytes!=frames*channels*width:
                raise StudioError('Empty, invalid or truncated PCM WAV')
            duration=frames/rate
            row.update(status='ok',frames=frames,sample_rate=rate,channels=channels,sample_width_bytes=width,duration_seconds=round(duration,6),timeline_start_seconds=round(cursor,6) if continuous else None,timeline_end_seconds=round(cursor+duration,6) if continuous else None,sha256=sha256(p))
            cursor+=duration
        except (StudioError,wave.Error,EOFError,OSError,ValueError,ZeroDivisionError) as e:
            row.update(status='blocked',error=str(e));continuous=False
        result.append(row)
    return {'episode_id':m['id'],'revision':m['revision'],'method':'Standard-library PCM WAV inspection; no transcript, loudness, pronunciation or subtitle verification', 'chapters':result,'complete':all(r['status']=='ok' for r in result),'total_seconds':round(cursor,6) if continuous else None}

def exists_file(root, path):
    try: return safe(root,path).is_file() and safe(root,path).stat().st_size>0
    except (StudioError,OSError): return False

def youtube_url(value):
    if not isinstance(value,str): return False
    p=urlparse(value); return p.scheme=='https' and (p.hostname in ('youtube.com','www.youtube.com','m.youtube.com','youtu.be')) and bool(p.path.strip('/'))

def check(root,m,stage):
    errors=[];idx=GATES.index(stage); required=GATES[:idx+1]
    for s in source_status(root):
        if not s.get('review_recorded'): errors.append('Source missing or review not recorded: '+s['source'])
    try:
        if not safe(root,m.get('episode_dir')).is_dir(): errors.append('Episode directory missing')
    except StudioError: errors.append('Episode not bound; use bind')
    for g in required:
        if not gate_ok(m,g): errors.append(f'Owner approval not recorded for revision {m["revision"]}: {g}')
    needed={'research':['claim_ledger'],'script':['production_script'],'assets':['asset_manifest'],'preview':['preview'],'render':[],'qc':['final_youtube','qc_report'],'publish_youtube':[],'publish_social':['vertical_manifest']}
    for g in required:
        for a in needed[g]:
            if not exists_file(root,m['artifacts'].get(a)): errors.append('Missing/non-file/empty artifact: '+a)
    if idx>=GATES.index('script'):
        for ch in m['chapters']:
            if not exists_file(root,ch.get('script')): errors.append('Missing clean narration script for '+ch['id'])
    if idx>=GATES.index('assets'):
        audio=inspect(root,m)
        if not audio['complete']: errors.extend('WAV '+r['chapter_id']+': '+r['error'] for r in audio['chapters'] if r['status']!='ok')
    if stage=='publish_social':
        yt=m['youtube']
        if not (youtube_url(yt.get('publication_url')) and yt.get('published_at') and yt.get('verification_reference')): errors.append('Verified live YouTube URL, publication timestamp and evidence required; CLI cannot verify online availability')
    return {'episode_id':m['id'],'revision':m['revision'],'stage':stage,'record_check_passed':not errors,'blockers':errors,'warning':'A record check is not editorial approval, provenance proof, online verification or authorization to publish. Actual human approvals and playback review remain mandatory.'}

def blank_gate(): return {'status':'pending','owner_reference':None,'revision':None,'artifact_reference':None,'recorded_at':None}

def bind(root,episode,folder):
    p,m=get_manifest(root,episode); dest=safe(root,folder)
    if not dest.is_dir(): raise StudioError('Folder does not exist; inspect real episode path first')
    rel=dest.relative_to(root).as_posix()
    if m.get('episode_dir')==rel: return {'episode_id':episode,'episode_dir':rel,'changed':False}
    # Back up first; retain prior state and never modify media.
    backup=safe(root,f'studio/handoffs/{episode}-before-bind-{stamp()}.json');write_new(backup,m)
    m['episode_dir']=rel;m['revision']+=1;m['gates']={g:blank_gate() for g in GATES};m['state']='planning';m['youtube']={'publication_url':None,'published_at':None,'verification_reference':None}
    # Old paths may point at previous episode; clear them, preserving backup.
    for ch in m['chapters']: ch['narration_wav']=None;ch['script']=None;ch['status']='unverified'
    m['artifacts']={k:None for k in m['artifacts']}
    tmp=p.with_name(p.name+'.'+stamp()+'.tmp');write_new(tmp,m);tmp.replace(p)
    return {'episode_id':episode,'episode_dir':rel,'changed':True,'revision':m['revision'],'backup':backup.relative_to(root).as_posix(),'note':'Chapter/artifact paths and approvals reset; edit the manifest with actual relative paths. No media changed.'}

def new_episode(root,episode,title,chapters):
    p=manifest_path(root,episode)
    if p.exists(): raise StudioError('Episode already exists; will not overwrite')
    m=read_json(safe(root,'studio/templates/episode_manifest.json'))
    s,a,e=[int(v[1:]) for v in episode.split('-')]
    m.update(id=episode,season=s,arc=a,episode=e,title=title,revision=1,chapters=[{'id':f'p{i:02d}','title':v,'narration_wav':None,'script':None,'status':'unverified'} for i,v in enumerate(chapters)],state='planning')
    validate_manifest(m,episode);write_new(p,m)
    return {'created':p.relative_to(root).as_posix(),'note':'Bind existing or manually created episode media folder later. No files outside the manifest created.'}

def status(root,m):
    next_gate=next((g for g in GATES if not gate_ok(m,g)),None)
    return {'episode_id':m['id'],'title':m['title'],'revision':m['revision'],'episode_dir':m.get('episode_dir'),'chapters':len(m['chapters']),'source_status':source_status(root),'recorded_approvals':{g:gate_ok(m,g) for g in GATES},'next_unrecorded_gate':next_gate,'state_label':m.get('state'),'note':'Recorded metadata only; see check and inspect-audio for current file checks.'}

def handoff(root,m):
    packet={'direction':'opencode_to_chatgpt','created_at':now(),'episode_id':m['id'],'base_revision':m['revision'],'manifest':m,'status':status(root,m),'audio_inspection':inspect(root,m),'research_check':check(root,m,'research'),'next_action':'Review blockers, provide approved source pack and file references, propose changes against this base revision. No automatically applied changes.'}
    p=safe(root,f'studio/handoffs/{m["id"]}-r{m["revision"]}-{stamp()}.json');write_new(p,packet)
    return {'created':p.relative_to(root).as_posix(),'note':'Local packet only; manually review it for sensitive or copyrighted content before sharing.'}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    sub=parser.add_subparsers(dest='cmd',required=True);sub.add_parser('doctor');
    for c in ('status','inspect-audio','handoff','check','bind','new'):
        p=sub.add_parser(c);p.add_argument('episode')
        if c=='check':p.add_argument('--stage',choices=GATES,required=True)
        if c=='bind':p.add_argument('--episode-dir',required=True)
        if c=='new':p.add_argument('--title',required=True);p.add_argument('--chapter',action='append',required=True)
    args=parser.parse_args(argv);root=args.root.resolve()
    try:
        if not (root/'studio'/'config'/'project.json').is_file(): raise StudioError('Not a studio workspace; use --root before the command')
        if args.cmd=='doctor': result={'workspace':str(root),'python':sys.version.split()[0],'tools':{t:shutil.which(t) for t in ('opencode','ffmpeg','ffprobe','git')},'source_status':source_status(root),'note':'Presence only; verify installed versions and actual CLI before use. No installation attempted.'}
        elif args.cmd=='bind':result=bind(root,args.episode,args.episode_dir)
        elif args.cmd=='new':result=new_episode(root,args.episode,args.title,args.chapter)
        else:
            _,m=get_manifest(root,args.episode)
            if args.cmd=='status':result=status(root,m)
            elif args.cmd=='inspect-audio':result=inspect(root,m)
            elif args.cmd=='check':result=check(root,m,args.stage)
            elif args.cmd=='handoff':result=handoff(root,m)
        print(json.dumps(result,indent=2,ensure_ascii=False))
        if args.cmd=='check' and not result['record_check_passed']:return 2
        if args.cmd=='inspect-audio' and not result['complete']:return 2
        return 0
    except (StudioError,OSError,ValueError,TypeError,KeyError) as e:
        print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
