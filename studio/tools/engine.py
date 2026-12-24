#!/usr/bin/env python3
"""Versioned, manifest-driven chapter/episode/vertical video engine.

All production writes go to a new exclusive run directory. Source media and
legacy prologue files are read-only. Validation and planning never render.
Python 3.11+; ffmpeg/ffprobe; Pillow only required for generated title cards.
"""
from __future__ import annotations
import argparse, concurrent.futures, datetime as dt, hashlib, json, math, os, re, shutil, subprocess, sys
from fractions import Fraction
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[2]
EP_RE=re.compile(r's\d{2,}-a\d{2,}-e\d{2,}\Z')
PART_RE=re.compile(r'p\d{2,}\Z')
ID_RE=re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
class EngineError(Exception):pass

def require(cond,msg):
    if not cond:raise EngineError(msg)
def integer(v,label,lo,hi):
    require(type(v)==int and lo<=v<=hi,f'{label} must be integer {lo}..{hi}');return v
def numeric(v,label,lo,hi):
    require(type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi,f'{label} must be finite {lo}..{hi}');return float(v)
def nonempty(v,label):
    require(isinstance(v,str) and bool(v.strip()),f'{label} missing');return v
def read_json(p):
    try:return json.loads(p.read_text(encoding='utf-8'))
    except (OSError,ValueError) as e:raise EngineError(f'Cannot read {p}: {e}') from e

def path(root,rel,exists=True):
    require(isinstance(rel,str) and rel.strip(), 'Expected workspace-relative path')
    raw=Path(rel);require(not raw.is_absolute() and '..' not in raw.parts,'Path must be workspace-relative: '+rel)
    p=(root/raw).resolve();require(p.is_relative_to(root),'Path escapes workspace: '+rel)
    if exists:require(p.is_file() and p.stat().st_size>0,'Missing/empty input: '+rel)
    return p

def hash_file(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def versioned_fingerprint(data,inputs):
    # Includes exact manifest bytes and inputs; approvals cannot be reused when either changes.
    material={'engine_schema':1,'engine_version':'3.0','engine_sha256':hash_file(Path(__file__)), 'manifest_sha256':hashlib.sha256(data).hexdigest(),'inputs':{k:v for k,v in sorted(inputs.items())}}
    return hashlib.sha256(json.dumps(material,sort_keys=True,separators=(',',':')).encode()).hexdigest(),material

def exec_read(argv):
    try:
        p=subprocess.run(argv,capture_output=True,text=True,encoding='utf-8',errors='replace',check=False)
    except OSError as e:raise EngineError(f'Executable {argv[0]} unavailable: {e}') from e
    require(p.returncode==0,f'{argv[0]} failed ({p.returncode}): {p.stderr[-1500:]}');return p.stdout

def probe(p,count=False):
    argv=['ffprobe','-v','error','-protocol_whitelist','file,pipe']+(['-count_packets'] if count else [])+['-show_streams','-show_format','-of','json',str(p)]
    return json.loads(exec_read(argv))
def stream(pr,kind):return next((s for s in pr.get('streams',[]) if s.get('codec_type')==kind),None)
def duration(pr,kind=None):
    st=stream(pr,kind) if kind else None
    for v in [(st or {}).get('duration'),pr.get('format',{}).get('duration')]:
        try:
            d=float(v)
            if math.isfinite(d) and d>0:return d
        except (ValueError,TypeError):pass
    raise EngineError('Media duration unavailable')
def rate(st):
    try:return float(Fraction(st.get('avg_frame_rate') or st.get('r_frame_rate') or '0/1'))
    except (ValueError,ZeroDivisionError):return 0

def canonical(root,p):return p.relative_to(root).as_posix()
def add_input(root,inputs,rel,expected=None):
    p=path(root,rel);key=canonical(root,p)
    if key not in inputs:inputs[key]=hash_file(p)
    if expected is not None:
        require(isinstance(expected,str) and re.fullmatch(r'[0-9a-fA-F]{64}',expected),'Invalid expected SHA-256: '+rel)
        require(inputs[key].lower()==expected.lower(),'Input SHA-256 mismatch: '+rel)
    return p

def video_settings(m,vertical=False):
    v=m.get('video',{});w=integer(v.get('width'), 'video.width', 160,3840);h=integer(v.get('height'),'video.height',90,3840)
    require(w%2==0 and h%2==0,'Video dimensions must be even')
    require((w*16==h*9) if vertical else (w*9==h*16),'Expected 9:16 vertical' if vertical else 'Expected 16:9 horizontal')
    fps=integer(v.get('fps'), 'video.fps', 12,60);crf=integer(v.get('crf',18),'video.crf',12,30)
    preset=v.get('preset','fast');require(preset in ('ultrafast','superfast','veryfast','faster','fast','medium','slow'),'Unsupported x264 preset')
    return {'width':w,'height':h,'fps':fps,'crf':crf,'preset':preset}

def studio_gate_ok(m,gate):
    g=m.get('gates',{}).get(gate,{})
    return bool(g.get('status')=='approved' and g.get('revision')==m.get('revision') and g.get('owner_reference') and g.get('artifact_reference') and g.get('recorded_at'))

def editorial_status(root,inputs,m,actual,kind):
    """Record checks only; no inferred canon or human approval."""
    blockers=[]
    try:
        cfg=read_json(add_input(root,inputs,'studio/config/project.json'));cutoff=cfg.get('canon_cutoff');require(cutoff,'Missing project canon cutoff')
        require(m.get('canon_cutoff')==cutoff,'Engine manifest canon_cutoff must match current project configuration')
        src=read_json(add_input(root,inputs,'studio/config/sources.json'))
        for name in ('canon_rules','lore_archive'):
            item=src.get(name,{})
            try:
                require(item.get('status')=='reviewed' and item.get('review_reference'),name+' has not been reviewed')
                # Private lore can be an archive or an enumerated directory. For a directory,
                # bind its source inventory and hash the reviewed inventory file, not arbitrary folders.
                pp=path(root,item.get('path'),False)
                if pp.is_dir():
                    require(name=='lore_archive','Canon rules must be a file')
                    require(any(x.is_file() and x.name.lower()!='readme.md' for x in pp.rglob('*')),'Lore source directory has no source files')
                    inventory=add_input(root,inputs,'studio/knowledge/source_inventory.csv');require(len(inventory.read_text(encoding='utf-8').splitlines())>1,'Directory source requires populated versioned source inventory')
                    # Hash the actual directory content without following links outside the workspace.
                    for f in sorted(pp.rglob('*')):
                        if f.is_file():add_input(root,inputs,canonical(root,f))
                else:
                    pp=add_input(root,inputs,item.get('path'))
                    if name=='canon_rules':require("copy the project's authoritative" not in pp.read_text(encoding='utf-8').lower(),'Canon rules are a placeholder')
            except (EngineError,OSError,TypeError,ValueError) as ex:blockers.append(str(ex))
    except (EngineError,OSError,TypeError,ValueError) as ex:blockers.append(str(ex))
    needed=('research','script') if kind=='chapter' else ('research','script','assets','preview','render')
    for gate in needed:
        if not studio_gate_ok(actual,gate):blockers.append('Studio owner approval missing/stale: '+gate)
    for name in ('claim_ledger','production_script'):
        try:add_input(root,inputs,actual.get('artifacts',{}).get(name))
        except (EngineError,OSError,TypeError,ValueError):blockers.append('Missing reviewed Studio artifact: '+name)
    if kind=='chapter':
        rev=m.get('editorial_review',{});require(isinstance(rev,dict),'editorial_review must be an object')
        for key in ('script_reference','timeline_reference','asset_reference'):
            if not isinstance(rev.get(key),str) or not rev[key].strip():blockers.append('Missing chapter editorial review reference: '+key)
    return blockers

def release_record(root,inputs,episode):
    pr=f'studio/episodes/{episode}.json';p=add_input(root,inputs,pr);m=read_json(p);yt=m.get('youtube',{});url=yt.get('publication_url');u=urlparse(url or '')
    require(u.scheme=='https' and u.hostname in ('youtube.com','www.youtube.com','m.youtube.com','youtu.be') and bool(u.path.strip('/')) and yt.get('published_at') and yt.get('verification_reference'), 'Verified live YouTube URL, timestamp and evidence must be recorded in studio episode manifest before vertical release production')
    require(m.get('id')==episode,'Studio episode manifest ID mismatch');require(studio_gate_ok(m,'publish_youtube'),'YouTube publication owner approval missing or stale');return m,yt

def validate(root,manifest):
    require(shutil.which('ffmpeg') and shutil.which('ffprobe'),'ffmpeg and ffprobe must be installed; no installation attempted')
    raw=manifest.read_bytes();m=json.loads(raw);require(isinstance(m,dict) and m.get('schema_version')==1,'Expected manifest schema_version 1')
    kind=m.get('kind');require(kind in ('chapter','episode','vertical'),'kind must be chapter, episode or vertical')
    episode=m.get('episode_id','');require(isinstance(episode,str) and EP_RE.fullmatch(episode),'Invalid episode_id (e.g. s01-a01-e01)')
    nonempty(m.get('title'),'title');integer(m.get('revision'),'revision',1,1000000)
    settings=video_settings(m,kind=='vertical');fps=settings['fps'];inputs={};report={'kind':kind,'episode_id':episode,'title':m['title'],'video':settings,'notes':[]};ctx={'manifest':m,'settings':settings,'inputs':inputs,'report':report}
    if kind=='chapter':
        chapter=m.get('chapter_id','');require(isinstance(chapter,str) and PART_RE.fullmatch(chapter),'Invalid chapter_id (e.g. p01)');report['chapter_id']=chapter
        require(not (episode=='s01-a01-e01' and chapter=='p00'),'Existing Episode 1 prologue is protected. Import its owner-approved export in episode assembly; do not render it with this engine.')
        actual=read_json(add_input(root,inputs,f'studio/episodes/{episode}.json'));require(actual.get('id')==episode and chapter in [c['id'] for c in actual.get('chapters',[])],'Chapter must exist in current Studio episode manifest')
        report['final_gate_blockers']=editorial_status(root,inputs,m,actual,'chapter')
        total=integer(m.get('duration_frames'),'duration_frames',1,2160000);ctx['total']=total;report['duration_frames']=total;report['duration_seconds']=round(total/fps,6)
        assets=m.get('assets');require(isinstance(assets,dict) and assets,'assets must be a nonempty object');infos={}
        for aid,a in assets.items():
            require(isinstance(aid,str) and ID_RE.fullmatch(aid),'Invalid asset ID');require(isinstance(a,dict),'Asset record must be object')
            typ=a.get('kind');require(typ in ('image','video','audio','font'),'Unsupported asset kind: '+aid)
            nonempty(a.get('source'),'asset source: '+aid);require(a.get('rights_status') in ('approved','review_needed','placeholder'),'Asset rights_status must be approved, review_needed, or placeholder: '+aid)
            require(type(a.get('reconstruction',False))==bool,'reconstruction must be boolean');p=add_input(root,inputs,a.get('path'),a.get('expected_sha256'))
            pr=None if typ=='font' else probe(p)
            if typ in ('image','video'):require(stream(pr,'video') is not None,'No visual stream: '+aid)
            if typ=='audio':require(stream(pr,'audio') is not None,'No audio stream: '+aid)
            if typ=='image':require(p.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'),'Image must be a supported still-image file: '+aid)
            infos[aid]={'asset':a,'path':p,'probe':pr}
        ctx['assets']=infos
        def asset(aid,types):
            require(isinstance(aid,str) and aid in infos,'Unknown asset ID: '+str(aid));require(infos[aid]['asset']['kind'] in types,'Wrong asset type: '+aid);return infos[aid]
        narr=m.get('narration');require(isinstance(narr,dict),'narration required');n=asset(narr.get('asset_id'),('audio',));require(n['path'].suffix.lower()=='.wav','Authoritative narration must be WAV')
        require(n['asset'].get('rights_status')=='approved','Narration asset must be approved')
        d=duration(n['probe'],'audio');offset=integer(narr.get('start_frame',0),'narration.start_frame',0,total-1);tail=integer(m.get('tail_frames',0),'tail_frames',0,total-1);expected=offset+math.ceil(d*fps-1e-7)+tail
        require(total>=offset+math.ceil(d*fps-1e-7) and abs(total-expected)<=1,f'Timeline vs narration mismatch: measured {d:.6f}s, expected approximately {expected} frames (including offset/tail), got {total}; set explicit tail and do not truncate narration')
        numeric(narr.get('gain_db',0),'narration.gain_db',-24,6);report['narration']={'path':canonical(root,n['path']),'sha256':inputs[canonical(root,n['path'])],'duration_seconds':d,'start_frame':offset,'tail_frames_declared':tail}
        scenes=m.get('scenes');require(isinstance(scenes,list) and scenes,'At least one scene required');ids=set();prev=None;prevprev=None
        for i,s in enumerate(scenes):
            require(isinstance(s,dict),'Scene must be object');sid=s.get('id');require(isinstance(sid,str) and ID_RE.fullmatch(sid) and sid not in ids,'Invalid/duplicate scene ID');ids.add(sid)
            a=integer(s.get('start_frame'),sid+'.start_frame',0,total-1);b=integer(s.get('end_frame'),sid+'.end_frame',a+1,total);n_frames=b-a
            if prev is None:require(a==0,'First scene must start at frame 0')
            else:
                require(prev['start_frame']<a<=prev['end_frame'] and b>prev['end_frame'],'Scene gap, unordered or nested: '+sid)
                if prevprev:require(a>=prevprev['end_frame'],'Triple overlap not supported: '+sid)
            typ=s.get('kind');require(typ in ('image','video','card'),'Unsupported scene kind: '+sid)
            if typ!='card':
                af=asset(s.get('asset_id'),(typ,));
                if typ=='video':
                    ss=numeric(s.get('source_start_seconds',0),sid+'.source_start_seconds',0,86400);require(duration(af['probe'],'video')+0.5/fps>=ss+n_frames/fps,'Video source too short: '+sid)
                if typ=='image':
                    mm=s.get('motion',{});require(isinstance(mm,dict),'motion must be object')
                    for k in ('zoom_start','zoom_end'):numeric(mm.get(k,1.0),sid+'.'+k,1,3)
                    for k in ('x_start','x_end','y_start','y_end'):numeric(mm.get(k,0.5),sid+'.'+k,0,1)
            else:
                nonempty(s.get('text'),sid+'.text');require(len(s['text'])<=300,'Card text too long')
                require(re.fullmatch(r'#[0-9a-fA-F]{6}',s.get('background','#10151e')) is not None,'Card background must be hex')
                if s.get('font_asset'):asset(s['font_asset'],('font',))
            for fade in ('fade_in_frames','fade_out_frames'):integer(s.get(fade,0),sid+'.'+fade,0,n_frames)
            require(s.get('fade_in_frames',0)+s.get('fade_out_frames',0)<=n_frames,'Overlapping within-scene fades: '+sid)
            g=s.get('grade',{});require(isinstance(g,dict),'grade must be object')
            for k,default,lo,hi in [('brightness',0,-0.5,0.5),('contrast',1,0.5,1.5),('saturation',1,0,2)]:numeric(g.get(k,default),sid+'.'+k,lo,hi)
            require(isinstance(s.get('overlays',[]),list),'overlays must be list')
            for ov in s.get('overlays',[]):
                of=asset(ov.get('asset_id'),('image',));x=numeric(ov.get('x',0),sid+'.overlay.x',0,1);y=numeric(ov.get('y',0),sid+'.overlay.y',0,1);ww=numeric(ov.get('width',0.5),sid+'.overlay.width',0.02,1);op=numeric(ov.get('opacity',1),'overlay.opacity',0,1);st=stream(of['probe'],'video');height=ww*settings['width']*int(st['height'])/int(st['width'])/settings['height'];require(x+ww<=1.001 and y+height<=1.001,'Overlay exceeds frame; reposition or resize explicitly: '+sid)
                o0=integer(ov.get('start_frame',a),'overlay.start_frame',a,b-1);integer(ov.get('end_frame',b),'overlay.end_frame',o0+1,b)
            # Editorial proof lives in source ledger; records may be empty for synthetic/visual drafts.
            require(isinstance(s.get('claim_ids',[]),list),'scene claim_ids must be list')
            prevprev,prev=prev,s
        require(prev['end_frame']==total,'Last scene must end at duration_frames');report['scene_count']=len(scenes);report['dissolve_count']=sum(a['end_frame']>b['start_frame'] for a,b in zip(scenes,scenes[1:]))
        tracks=m.get('audio_tracks',[]);require(isinstance(tracks,list) and len(tracks)<=12,'audio_tracks must be list with at most 12 entries')
        for tr in tracks:
            af=asset(tr.get('asset_id'),('audio',));require(tr.get('asset_id')!=narr.get('asset_id'),'Do not duplicate narration as music/SFX')
            st=integer(tr.get('start_frame',0),'track.start_frame',0,total-1);en=integer(tr.get('end_frame',total),'track.end_frame',st+1,total);numeric(tr.get('gain_db',-20),'track.gain_db',-60,6);require(type(tr.get('loop',False))==bool,'track.loop must be boolean')
            if not tr.get('loop',False):require(duration(af['probe'],'audio')+1/fps>=(en-st)/fps,'Non-looped audio shorter than range; shorten range or set explicit loop')
        caps=m.get('captions',[]);require(isinstance(caps,list),'captions must be list');end=0
        for c in caps:
            a=integer(c.get('start_frame'),'caption.start_frame',end,total-1);b=integer(c.get('end_frame'),'caption.end_frame',a+1,total);tx=nonempty(c.get('text'),'caption.text');require(len(tx)<=180 and len(tx.splitlines())<=2,'Caption max 180 characters and two lines');end=b
        require(type(m.get('burn_captions',False))==bool,'burn_captions must be boolean');require(not m.get('burn_captions') or caps,'No captions to burn')
        report['asset_rights_pending']=[aid for aid,x in infos.items() if x['asset']['rights_status']!='approved'];report['notes']+=['Narration checksum measured; no source WAV modified. Captions require human/transcript alignment review.', 'No lore or rights verification is inferred from file presence.']
    elif kind=='episode':
        parts=m.get('parts');require(isinstance(parts,list) and parts,'Provide ordered parts');actual=read_json(add_input(root,inputs,f'studio/episodes/{episode}.json'));require(actual.get('id')==episode,'Studio episode ID mismatch')
        report['final_gate_blockers']=editorial_status(root,inputs,m,actual,'episode')
        ids=[p.get('chapter_id') for p in parts];expected=[c['id'] for c in actual.get('chapters',[])];require(ids==expected and len(ids)==len(set(ids)),'Episode parts must match all Studio manifest chapters in exact order; partial compilations are not full episodes')
        partinfo=[];cursor=0;seen=set()
        for pr in parts:
            require(pr.get('owner_review_reference') and isinstance(pr.get('owner_review_reference'),str),'Owner reviewed part reference required');
            if episode=='s01-a01-e01' and pr.get('chapter_id')=='p00':require(pr.get('expected_sha256'),'Protected legacy prologue import requires exact previously reviewed export SHA-256')
            p=add_input(root,inputs,pr.get('path'),pr.get('expected_sha256'));require(p not in seen,'Same part file used more than once');seen.add(p)
            f=probe(p);v=stream(f,'video');a=stream(f,'audio');require(v and a,'Part needs video and audio: '+str(p));vd=duration(f,'video');ad=duration(f,'audio');require(abs(vd-ad)<=0.25,'Part A/V duration mismatch > 0.25s: '+str(p))
            frames=max(1,round(vd*fps));cap=None
            if pr.get('caption_path'):cap=add_input(root,inputs,pr['caption_path']);parse_srt(cap.read_text(encoding='utf-8-sig'))
            partinfo.append(dict(record=pr,path=p,frames=frames,start_frame=cursor,caption=cap));cursor+=frames
        ctx['parts']=partinfo;ctx['total']=cursor;report.update(duration_frames=cursor,duration_seconds=cursor/fps,parts=[{'chapter_id':x['record']['chapter_id'],'title':x['record'].get('title') or next(c['title'] for c in actual['chapters'] if c['id']==x['record']['chapter_id']),'start_frame':x['start_frame'],'frames':x['frames'],'path':canonical(root,x['path'])} for x in partinfo]);report['notes'].append('Part durations are probed; normalized derivatives are created in a new run. The original prologue and all chapter masters remain unchanged.')
    else:
        actual,yt=release_record(root,inputs,episode);chapter=m.get('chapter_id');require(chapter in [c['id'] for c in actual.get('chapters',[])],'Unknown chapter ID');report['chapter_id']=chapter
        require(m.get('owner_review_reference'),'Owner reviewed master reference required');p=add_input(root,inputs,m.get('source_path'),m.get('expected_sha256'));pr=probe(p);require(stream(pr,'video') and stream(pr,'audio'),'Vertical source must contain audio and video')
        start=numeric(m.get('start_seconds'), 'start_seconds',0,86400);n=integer(m.get('duration_frames'),'duration_frames',1,settings['fps']*600);require(start+n/fps<=duration(pr,'video')+0.5/fps,'Vertical clip is out of range');mode=m.get('framing','fit');require(mode in ('fit','crop'),'framing must be fit or crop');numeric(m.get('focus_x',0.5),'focus_x',0,1);numeric(m.get('focus_y',0.5),'focus_y',0,1)
        source_kind=m.get('source_kind','chapter_master');require(source_kind in ('chapter_master','episode_master'),'Choose source_kind chapter_master or episode_master')
        if source_kind=='episode_master':
            proof=read_json(add_input(root,inputs,m.get('assembly_report_path')));require(proof.get('kind')=='episode' and proof.get('episode_id')==episode and proof.get('status')=='rendered_needs_review','Invalid assembly report')
            require(proof.get('result',{}).get('master',{}).get('sha256')==inputs[canonical(root,p)],'Vertical source hash differs from assembly report')
            part=next((x for x in proof.get('result',{}).get('chapter_offsets',[]) if x.get('chapter_id')==chapter),None);require(part is not None,'Chapter not found in assembly report');original_fps=proof['result']['master']['fps'];lower=part['start_frame']/original_fps;upper=(part['start_frame']+part['frames'])/original_fps
            require(start>=lower-0.001 and start+n/fps<=upper+0.001,'Vertical edit crosses chapter boundary from assembly report')
        caps=m.get('captions',[]);require(isinstance(caps,list),'Vertical captions must be list');prev=0
        for c in caps:
            aa=integer(c.get('start_frame'),'caption.start_frame',prev,n-1);bb=integer(c.get('end_frame'),'caption.end_frame',aa+1,n);tx=nonempty(c.get('text'),'caption.text');require(len(tx)<=120 and len(tx.splitlines())<=2,'Vertical caption max 120 characters and two lines');prev=bb
        require(type(m.get('burn_captions',False))==bool,'burn_captions must be boolean');require(not m.get('burn_captions') or caps,'No vertical captions to burn')
        ctx['source']=p;ctx['total']=n;report.update(duration_frames=n,duration_seconds=n/fps,youtube_url=yt['publication_url']);report['notes'].append('YouTube record presence validated, not online availability; owner must confirm the link is live. No automatic upload or ad spend.')
    fingerprint,material=versioned_fingerprint(raw,inputs);ctx['fingerprint']=fingerprint;report['fingerprint']=fingerprint;report['fingerprint_material']=material;report['status']='validated';return ctx

# SRT timestamps do not establish alignment; they only preserve supplied timing.
def srt_time(s):
    ms=round(s*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);sec,ms=divmod(ms,1000);return f'{h:02d}:{m:02d}:{sec:02d},{ms:03d}'
def write_srt(p,rows):
    with p.open('x',encoding='utf-8',newline='\n') as f:
        f.write('\n'.join(f'{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n' for i,(a,b,text) in enumerate(rows,1)))
def parse_srt(txt):
    rows=[]
    def sec(v):
        h,m,s=v.replace(',','.').split(':');return int(h)*3600+int(m)*60+float(s)
    for block in re.split(r'\n\s*\n',txt.replace('\r\n','\n').strip()):
        if not block:continue
        ls=block.splitlines();require(len(ls)>=3 and ls[0].strip().isdigit(),'Invalid SRT block');g=re.fullmatch(r'(\d{2,}:\d{2}:\d{2}[,.]\d{3})\s+-->\s+(\d{2,}:\d{2}:\d{2}[,.]\d{3})',ls[1].strip());require(g is not None,'Invalid SRT time');a,b=map(sec,g.groups());require(0<=a<b and (not rows or a>=rows[-1][1]),'Overlapping or invalid SRT captions');rows.append((a,b,'\n'.join(ls[2:])))
    return rows

def seconds(frames,fps):return f'{frames/fps:.9f}'
def ffbase():return ['ffmpeg','-n','-nostdin','-hide_banner','-loglevel','error','-filter_threads','1','-filter_complex_threads','1']
def encoder(v):return ['-c:v','libx264','-preset',v['preset'],'-crf',str(v['crf']),'-pix_fmt','yuv420p','-threads','1','-video_track_timescale',str(v['fps']*1000),'-movflags','+faststart']
def run_cmd(argv,log,cwd):
    # Restrict input protocols to local file/pipe. No shell or network model calls.
    if argv[0]=='ffmpeg':
        argv=[x for token in argv for x in (['-protocol_whitelist','file,pipe','-i'] if token=='-i' else [token])]
    with log.open('x',encoding='utf-8') as f:
        f.write(json.dumps(argv,ensure_ascii=False)+'\n');f.flush()
        p=subprocess.run(argv,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=False)
    require(p.returncode==0,f'Command failed ({p.returncode}); inspect {log}')
def packet_count(st):
    for key in ('nb_read_packets','nb_frames'):
        try:return int(st.get(key))
        except (ValueError,TypeError):pass
    return None

def verify_picture(p,v,n,with_audio=False):
    pr=probe(p,count=True);st=stream(pr,'video');require(st is not None,'Missing video stream: '+p.name)
    found=packet_count(st);require(found==n,f'Unexpected video frame count {found} != {n}: {p.name}');require(int(st['width'])==v['width'] and int(st['height'])==v['height'] and abs(rate(st)-v['fps'])<0.01 and st.get('codec_name')=='h264','Video spec mismatch: '+p.name)
    require(abs(duration(pr,'video')-n/v['fps'])<=max(0.05,1/v['fps']),'Video duration mismatch: '+p.name)
    a=stream(pr,'audio')
    if with_audio:
        require(a and a.get('codec_name')=='aac' and int(a.get('sample_rate',0))==48000 and int(a.get('channels',0))==2,'Expected AAC 48 kHz stereo: '+p.name)
        require(abs(duration(pr,'audio')-n/v['fps'])<=max(0.12,2/v['fps']),'Audio duration mismatch: '+p.name)
    return {'file':p.name,'frames':found,'width':int(st['width']),'height':int(st['height']),'fps':rate(st),'video_codec':st.get('codec_name'),'audio_codec':a.get('codec_name') if a else None,'sha256':hash_file(p),'size_bytes':p.stat().st_size}

def make_card(s,p,v,fontpath=None):
    try:from PIL import Image,ImageDraw,ImageFont
    except ImportError as e:raise EngineError('Pillow is required for generated title cards; request approval to install or use an image asset.') from e
    w,h=v['width'],v['height'];im=Image.new('RGB',(w,h),s.get('background','#10151e'));d=ImageDraw.Draw(im)
    maxw=w*0.84;maxh=h*0.58;chosen=None
    for sz in range(max(18,int(h*.082)),11,-2):
        try:f=ImageFont.truetype(str(fontpath or 'DejaVuSans.ttf'),sz)
        except OSError:
            if fontpath:raise EngineError('Cannot open approved font asset')
            try:f=ImageFont.load_default(size=sz)
            except TypeError:f=ImageFont.load_default()
        lines=[]
        for para in s['text'].splitlines():
            words=para.split();line=''
            for word in words:
                trial=(line+' '+word).strip()
                if d.textlength(trial,font=f)>maxw and line:lines.append(line);line=word
                else:line=trial
            if line:lines.append(line)
        txt='\n'.join(lines);bb=d.multiline_textbbox((0,0),txt,font=f,spacing=max(3,sz//3),align='center')
        if bb[2]-bb[0]<=maxw and bb[3]-bb[1]<=maxh:chosen=(f,txt,bb,max(3,sz//3));break
    require(chosen is not None,'Card text does not fit; shorten it')
    f,txt,bb,spacing=chosen;d.multiline_text((w/2-(bb[2]+bb[0])/2,h/2-(bb[3]+bb[1])/2),txt,font=f,fill='#f2e9d6',spacing=spacing,align='center')
    im.save(p)

def scale_filter(v,fit=False):
    w,h=v['width'],v['height'];return f'scale={w}:{h}:force_original_aspect_ratio={"decrease" if fit else "increase"},'+(f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black' if fit else f'crop={w}:{h}')+',setsar=1'

def render_scene(s,idx,ctx,run,limit=None):
    v=ctx['settings'];fps=v['fps'];w,h=v['width'],v['height'];n=s['end_frame']-s['start_frame'];expected=limit if limit is not None else n;name=f'scene_{idx:04d}';out=run/(name+'.mp4');args=ffbase();assets=ctx['assets'];typ=s['kind']
    if typ=='card':
        p=run/(name+'_card.png');fp=assets[s['font_asset']]['path'] if s.get('font_asset') else None;make_card(s,p,v,fp);args+=['-loop','1','-framerate',str(fps),'-i',str(p)]
    elif typ=='image':args+=['-loop','1','-framerate',str(fps),'-i',str(assets[s['asset_id']]['path'])]
    else:args+=['-ss',str(s.get('source_start_seconds',0)),'-i',str(assets[s['asset_id']]['path'])]
    for ov in s.get('overlays',[]):args+=['-loop','1','-framerate',str(fps),'-i',str(assets[ov['asset_id']]['path'])]
    motion=s.get('motion',{}) if typ=='image' else {};zs=motion.get('zoom_start',1);ze=motion.get('zoom_end',1);xc0=motion.get('x_start',.5);xc1=motion.get('x_end',.5);yc0=motion.get('y_start',.5);yc1=motion.get('y_end',.5)
    if typ=='image' and (zs!=1 or ze!=1 or xc0!=xc1 or yc0!=yc1):
        d=max(n-1,1);z=f'({zs}+({ze}-{zs})*on/{d})';x=f'clip(iw*({xc0}+({xc1}-{xc0})*on/{d})-iw/zoom/2,0,iw-iw/zoom)';y=f'clip(ih*({yc0}+({yc1}-{yc0})*on/{d})-ih/zoom/2,0,ih-ih/zoom)';base=f'scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z=\'{z}\':x=\'{x}\':y=\'{y}\':d=1:s={w}x{h}:fps={fps},setsar=1'
    else:base=f'fps={fps},'+scale_filter(v)
    g=s.get('grade',{});base+=f',eq=brightness={g.get("brightness",0)}:contrast={g.get("contrast",1)}:saturation={g.get("saturation",1)}'
    graph=[f'[0:v]{base},format=yuv420p[bg0]'];last='bg0'
    for i,ov in enumerate(s.get('overlays',[]),1):
        ow=max(2,round(ov.get('width',.5)*w/2)*2);x=round(ov.get('x',0)*w);y=round(ov.get('y',0)*h);a=ov.get('start_frame',s['start_frame'])-s['start_frame'];b=ov.get('end_frame',s['end_frame'])-s['start_frame']-1
        graph.append(f'[{i}:v]fps={fps},scale={ow}:-2,format=rgba,colorchannelmixer=aa={ov.get("opacity",1)}[ov{i}]');graph.append(f'[{last}][ov{i}]overlay=x={x}:y={y}:enable=\'between(n,{a},{b})\'[bg{i}]');last=f'bg{i}'
    filters=[]
    if s.get('fade_in_frames',0):filters.append(f'fade=t=in:s=0:n={s["fade_in_frames"]}')
    if s.get('fade_out_frames',0):filters.append(f'fade=t=out:s={n-s["fade_out_frames"]}:n={s["fade_out_frames"]}')
    filters+=['setsar=1','format=yuv420p'];graph.append(f'[{last}]'+','.join(filters)+'[out]')
    args+=['-filter_complex',';'.join(graph),'-map','[out]','-frames:v',str(expected),'-an']+encoder(v)+[str(out)];run_cmd(args,run/(name+'.log'),run);return out,verify_picture(out,v,expected)

def concat_list(paths,where,durations=None):
    # Internal files only, controlled names and shared parent. No external paths or shell expansion.
    require(all(p.parent==where.parent and ID_RE.fullmatch(p.stem) for p in paths),'Unexpected concat input path')
    with where.open('x',encoding='utf-8',newline='\n') as f:
        for i,p in enumerate(paths):
            f.write(f"file '{p.name}'\n")
            if durations is not None:f.write(f'duration {durations[i]:.9f}\n')

def join_scenes(paths,ctx,run):
    v=ctx['settings'];fps=v['fps'];scenes=ctx['manifest']['scenes'];out=run/'picture.mp4';total=ctx['total']
    if len(paths)==1:shutil.copyfile(paths[0],out);return out,verify_picture(out,v,total)
    # Bounded-memory dissolve: only neighboring tail/head overlap frames are blended.
    # Trim each scene's nonoverlap core once, then join cores + bridges by packet copy.
    # Unlike a giant xfade graph, no need to decode every scene simultaneously.
    pieces=[];counts=[]
    overlaps=[a['end_frame']-b['start_frame'] for a,b in zip(scenes,scenes[1:])]
    for i,(p,s) in enumerate(zip(paths,scenes)):
        left=overlaps[i-1] if i else 0;right=overlaps[i] if i<len(overlaps) else 0;length=s['end_frame']-s['start_frame'];core=length-left-right
        require(core>=0,'Overlapping transitions consume more than a scene')
        if core:
            if left==0 and right==0:piece=p
            else:
                piece=run/f'core_{i:04d}.mp4';fil=f'trim=start_frame={left}:end_frame={length-right},setpts=PTS-STARTPTS,fps={fps},format=yuv420p'
                run_cmd(ffbase()+['-i',str(p),'-vf',fil,'-frames:v',str(core),'-an']+encoder(v)+[str(piece)],run/f'core_{i:04d}.log',run);verify_picture(piece,v,core)
            pieces.append(piece);counts.append(core)
        if right:
            bridge=run/f'bridge_{i:04d}.mp4';fmt=f'setpts=PTS-STARTPTS,fps={fps},settb=1/{fps},format=yuv420p'
            graph=f'[0:v]trim=start_frame={length-right}:end_frame={length},{fmt}[a];[1:v]trim=start_frame=0:end_frame={right},{fmt}[b];[a][b]xfade=transition=fade:duration={seconds(right,fps)}:offset=0,format=yuv420p[out]'
            run_cmd(ffbase()+['-i',str(p),'-i',str(paths[i+1]),'-filter_complex',graph,'-map','[out]','-frames:v',str(right),'-an']+encoder(v)+[str(bridge)],run/f'bridge_{i:04d}.log',run);verify_picture(bridge,v,right);pieces.append(bridge);counts.append(right)
    require(sum(counts)==total,'Internal scene/transition frame total mismatch')
    ls=run/'scenes.txt';concat_list(pieces,ls,[n/fps for n in counts]);run_cmd(ffbase()+['-f','concat','-safe','1','-i',str(ls),'-map','0:v:0','-an','-c:v','copy','-movflags','+faststart',str(out)],run/'join.log',run)
    return out,verify_picture(out,v,total)

def mix_chapter(pic,ctx,run):
    v=ctx['settings'];fps=v['fps'];total=ctx['total'];m=ctx['manifest'];n=m['narration'];assets=ctx['assets'];out=run/'master.mp4';args=ffbase()+['-i',str(pic),'-i',str(assets[n['asset_id']]['path'])];tracks=m.get('audio_tracks',[])
    for tr in tracks:
        if tr.get('loop',False):args+=['-stream_loop','-1']
        args+=['-i',str(assets[tr['asset_id']]['path'])]
    end=seconds(total,fps);graph=[]
    for i,tr in enumerate([n]+tracks,1):
        start=tr.get('start_frame',0);finish=total if i==1 else tr.get('end_frame',total);gain=tr.get('gain_db',0 if i==1 else -20);delay=round(start/fps*1000);length=seconds(finish-start,fps)
        graph.append(f'[{i}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=duration={length},asetpts=PTS-STARTPTS,volume={gain}dB,adelay={delay}:all=1,apad,atrim=duration={end}[a{i}]')
    ins=''.join(f'[a{i}]' for i in range(1,len(tracks)+2));graph.append(f'{ins}amix=inputs={len(tracks)+1}:normalize=0:duration=longest,alimiter=limit=0.95:level=0:latency=1,atrim=duration={end}[mix]')
    args+=['-filter_complex',';'.join(graph),'-map','0:v:0','-map','[mix]','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-t',end,'-movflags','+faststart',str(out)];run_cmd(args,run/'mix.log',run);return out,verify_picture(out,v,total,True)

def render_chapter(ctx,run,workers):
    m=ctx['manifest'];v=ctx['settings'];fps=v['fps'];results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures=[pool.submit(render_scene,s,i,ctx,run) for i,s in enumerate(m['scenes'])]
        for f in futures:results.append(f.result())
    pic,picture_check=join_scenes([p for p,_ in results],ctx,run);out,master= mix_chapter(pic,ctx,run);report={'scenes':[r for _,r in results],'picture':picture_check,'master':master}
    caps=m.get('captions',[])
    if caps:
        write_srt(run/'captions.srt',[(c['start_frame']/fps,c['end_frame']/fps,c['text']) for c in caps]);report['captions']='captions.srt'
        if m.get('burn_captions'):
            burnt=run/'captioned.mp4';run_cmd(ffbase()+['-i',str(out),'-vf',"subtitles=captions.srt:force_style='FontSize=19,Alignment=2,MarginV=18,Outline=2'",'-map','0:v:0','-map','0:a:0']+encoder(v)+['-c:a','copy',str(burnt)],run/'caption.log',run);report['captioned']=verify_picture(burnt,v,ctx['total'],True)
    return report

def render_episode(ctx,run):
    v=ctx['settings'];fps=v['fps'];pictures=[];waves=[];caps=[];part_checks=[]
    # Normalize each part in isolation to bounded resource usage. Preserve inputs.
    for i,x in enumerate(ctx['parts']):
        pic=run/f'part_{i:03d}.mp4';wav=run/f'part_{i:03d}.wav';n=x['frames'];end=seconds(n,fps)
        run_cmd(ffbase()+['-i',str(x['path']),'-map','0:v:0','-vf',f'fps={fps},'+scale_filter(v,True)+f',tpad=stop_mode=clone:stop_duration={1/fps:.9f}','-frames:v',str(n),'-an']+encoder(v)+[str(pic)],run/f'part_{i:03d}_video.log',run);part_checks.append(verify_picture(pic,v,n))
        run_cmd(ffbase()+['-i',str(x['path']),'-map','0:a:0','-af',f'aresample=48000,apad,atrim=duration={end}','-ar','48000','-ac','2','-c:a','pcm_s16le',str(wav)],run/f'part_{i:03d}_audio.log',run);pictures.append(pic);waves.append(wav)
        if x['caption']:
            for a,b,t in parse_srt(x['caption'].read_text(encoding='utf-8-sig')):
                require(b<=n/fps+0.02,'Part captions exceed measured duration');off=x['start_frame']/fps;caps.append((a+off,min(b,n/fps)+off,t))
    pl=run/'pictures.txt';al=run/'audio.txt';durations=[x['frames']/fps for x in ctx['parts']];concat_list(pictures,pl,durations);concat_list(waves,al,durations);out=run/'episode_master.mp4'
    run_cmd(ffbase()+['-f','concat','-safe','1','-i',str(pl),'-f','concat','-safe','1','-i',str(al),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-t',seconds(ctx['total'],fps),'-movflags','+faststart',str(out)],run/'assembly.log',run)
    report={'parts':part_checks,'master':verify_picture(out,v,ctx['total'],True),'chapter_offsets':ctx['report']['parts']}
    if caps:
        write_srt(run/'episode_captions.srt',caps);report['captions']='episode_captions.srt';report['caption_coverage']='partial' if any(not x['caption'] for x in ctx['parts']) else 'all parts supplied captions (alignment still unverified)'
    return report

def render_vertical(ctx,run):
    m=ctx['manifest'];v=ctx['settings'];w,h=v['width'],v['height'];fps=v['fps'];n=ctx['total'];end=seconds(n,fps);out=run/'vertical_master.mp4';mode=m.get('framing','fit')
    if mode=='fit':fil=scale_filter(v,True)
    else:
        x=m.get('focus_x',.5);y=m.get('focus_y',.5);fil=f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-ow)*{x}:(ih-oh)*{y},setsar=1'
    args=ffbase()+['-ss',str(m['start_seconds']),'-i',str(ctx['source']),'-map','0:v:0','-map','0:a:0','-vf',f'fps={fps},'+fil,'-frames:v',str(n),'-af',f'aresample=48000,apad,atrim=duration={end}','-ar','48000','-ac','2']+encoder(v)+['-c:a','aac','-b:a','192k','-t',end,str(out)];run_cmd(args,run/'vertical.log',run)
    report={'master':verify_picture(out,v,n,True),'youtube_url':ctx['report']['youtube_url'],'note':'Review vertical safe areas, captions, audio, CTA and actual live YouTube link; no publishing performed.'}
    if m.get('captions'):
        write_srt(run/'captions.srt',[(c['start_frame']/fps,c['end_frame']/fps,c['text']) for c in m['captions']]);report['captions']='captions.srt'
        if m.get('burn_captions'):
            burnt=run/'vertical_captioned.mp4';run_cmd(ffbase()+['-i',str(out),'-vf',"subtitles=captions.srt:force_style='FontSize=16,Alignment=2,MarginV=42,Outline=2,MarginL=16,MarginR=16'",'-map','0:v:0','-map','0:a:0']+encoder(v)+['-c:a','copy',str(burnt)],run/'caption.log',run);report['captioned']=verify_picture(burnt,v,n,True)
    return report

def with_sample(ctx,scene_id,frames):
    require(ctx['manifest']['kind']=='chapter','Scene sample requires a chapter manifest')
    scene=next((s for s in ctx['manifest']['scenes'] if s['id']==scene_id),None);require(scene is not None,'Scene ID not found')
    length=scene['end_frame']-scene['start_frame'];integer(frames,'sample frames',1,min(120,length))
    ctx['sample']={'scene_id':scene_id,'frames':frames,'start_frame':scene['start_frame'],'mode':'visual-only first frames of original scene'}
    base=ctx['fingerprint'];new=hashlib.sha256(json.dumps({'base_fingerprint':base,'sample':ctx['sample']},sort_keys=True).encode()).hexdigest();ctx['report']['base_fingerprint']=base;ctx['report']['sample']=ctx['sample'];ctx['fingerprint']=new;ctx['report']['fingerprint']=new;return ctx

def preview_grant_check(root,ctx,grant,approval_path,workers,grant_sha256):
    """A standing, owner-authored, local chapter preview grant, not a final receipt.
    Does not infer rights: the owner-reviewed allowlist binds exact media hashes.
    """
    m=ctx['manifest'];report=ctx['report'];episode=m['episode_id'];chapter=m.get('chapter_id')
    require(grant.get('schema_version')==1 and grant.get('grant_type')=='chapter_preview_v1'
            and grant.get('approved') is True and grant.get('kind')=='chapter'
            and grant.get('scope')=='preview','Invalid or inactive chapter preview grant')
    require(m['kind']=='chapter' and grant.get('episode_id')==episode and grant.get('chapter_id')==chapter,
            'Preview grant applies only to its exact chapter')
    require(not(episode=='s01-a01-e01' and chapter=='p00'),'Protected prologue cannot use a preview grant')
    relative=f'studio/engine/specs/{episode}/{chapter}-owner-preview-grant.local.json'
    expected=root/relative
    require(approval_path==expected.resolve() and expected.resolve()==expected
            and not any((root/Path(*Path(relative).parts[:i])).is_symlink() for i in range(1,len(Path(relative).parts)+1)),
            'Owner grant must be at the designated local-only owner path (no symlinks)')
    owner=nonempty(grant.get('owner_reference'),'Owner grant owner_reference')
    recorded=nonempty(grant.get('recorded_at'),'Owner grant recorded_at')
    expiry=nonempty(grant.get('expires_at'),'Owner grant expires_at')
    try:
        start=dt.datetime.fromisoformat(recorded.replace('Z','+00:00'));end=dt.datetime.fromisoformat(expiry.replace('Z','+00:00'))
        require(start.tzinfo is not None and end.tzinfo is not None,'Grant timestamps must include timezone')
        require(start<=dt.datetime.now(dt.timezone.utc)<end and end-start<=dt.timedelta(days=30),'Grant expired, not active, or exceeds 30 days')
    except ValueError as e:raise EngineError('Invalid grant timestamp') from e
    require(grant.get('canon_cutoff')==m.get('canon_cutoff'),'Preview grant canon cutoff changed')
    require(grant.get('duration_frames')==ctx['total'] and grant.get('tail_frames')==m.get('tail_frames',0)
            and grant.get('narration_start_frame')==m['narration'].get('start_frame',0),'Preview grant timing changed')
    for k in ('width','height','fps'):
        require(grant.get('video',{}).get(k)==ctx['settings'][k],'Preview grant video setting changed: '+k)
    require(workers<=integer(grant.get('max_workers'),'grant.max_workers',1,4),'Preview grant worker limit exceeded')
    require(not ctx.get('sample') or grant.get('allow_samples') is True,'Grant does not allow separate samples')
    require(grant.get('authentic_visuals_only') is True and grant.get('narration_only') is True,
            'Grant must be private authentic-visual, narration-only mode')
    require(not m.get('audio_tracks',[]),'Preview grant permits narration only')
    require(m['narration'].get('gain_db',0)==grant.get('narration_gain_db',0),'Narration output gain changed')
    require(report['narration']['sha256']==grant.get('narration_sha256'),'Preview grant narration SHA-256 changed')
    sp=path(root,grant.get('script_path'));sh=hash_file(sp)
    require(sh==grant.get('script_sha256'),'Preview grant approved script SHA-256 changed')
    normalize=lambda s:' '.join(s.split())
    require(m.get('burn_captions') is True and normalize(' '.join(c['text'] for c in m.get('captions',[])))==normalize(sp.read_text(encoding='utf-8-sig')),
            'Caption wording must match the entire approved narration script; only wrapping/timing may change')
    require(all(s.get('kind') in ('image','video') for s in m['scenes']),'Authentic preview forbids placeholder/title cards')
    allowed=grant.get('assets');require(isinstance(allowed,list) and allowed,'Preview grant asset allowlist missing')
    by_hash={}
    for row in allowed:
        require(isinstance(row,dict),'Invalid preview grant asset entry')
        h=row.get('sha256');require(isinstance(h,str) and re.fullmatch(r'[0-9a-f]{64}',h) and h not in by_hash,'Invalid/duplicate asset SHA-256 in grant')
        require(row.get('kind') in ('image','video','font') and row.get('scope')=='private_preview'
                and row.get('review_status')=='eligible','Grant asset needs eligible private-preview decision')
        nonempty(row.get('source'),'Grant asset source')
        nonempty(row.get('rights_basis'),'Grant asset applicable usage basis')
        nonempty(row.get('review_reference'),'Grant asset rights review reference')
        if row['kind'] in ('image','video'):
            require(row.get('authentic_game_material') is True and row.get('crop_allowed') is True,
                    'Game visual must be authenticated and crop/animation use reviewed')
        by_hash[h]=row
    for aid,info in ctx['assets'].items():
        a=info['asset'];typ=a['kind'];h=ctx['inputs'][canonical(root,info['path'])]
        if aid==m['narration']['asset_id']:continue
        require(typ in ('image','video','font') and h in by_hash and by_hash[h]['kind']==typ,
                'Asset not in owner-reviewed preview allowlist: '+aid)
        require(a.get('rights_status')!='placeholder' and not a.get('reconstruction',False),
                'Placeholder or reconstruction is not permitted by authentic preview grant: '+aid)
        require(a.get('scope')!='reference_only' and a.get('render_allowed') is not False,
                'Reference-only asset in technical manifest: '+aid)
        if typ=='font':require(a.get('rights_status')=='approved','Font needs approved usage')
    # A grant does not set final rights or Studio gates. Derive a run receipt
    # using this exact validated fingerprint; snapshot the grant separately.
    return {'approved':True,'kind':'chapter','scope':'preview','fingerprint':ctx['fingerprint'],
            'owner_reference':owner,'recorded_at':recorded,'authorization':'standing_chapter_preview_grant',
            'grant_sha256':grant_sha256,'grant_path':relative,'script_path':canonical(root,sp),
            'script_sha256':sh,'expires_at':expiry,'note':'Private review only; no release or final approval.',
            'asset_review_count':len(by_hash)}

def approval_check(root,ctx,approval_path,workers=1):
    require(approval_path is not None,'Execution requires a separate owner approval JSON file')
    raw=approval_path.read_bytes();a=json.loads(raw)
    require(isinstance(a,dict),'Approval must be an object')
    if a.get('grant_type') is not None:return preview_grant_check(root,ctx,a,approval_path,workers,hashlib.sha256(raw).hexdigest())
    require(a.get('approved') is True and a.get('fingerprint')==ctx['fingerprint'] and a.get('kind')==ctx['manifest']['kind'] and a.get('owner_reference') and a.get('recorded_at'),'Missing/stale approval for exact plan fingerprint; owner must approve actual input revisions')
    scope=a.get('scope');require(scope in ('preview','final','promotion'),'approval scope must be preview, final or promotion')
    if ctx.get('sample'):require(scope=='preview','Scene sample requires preview approval')
    if ctx['manifest']['kind']=='chapter':require(scope in ('preview','final'),'Chapter requires preview or final scope')
    if ctx['manifest']['kind']=='vertical':require(scope=='promotion','Vertical requires explicit promotion approval')
    if ctx['manifest']['kind']=='episode':require(scope=='final','Full episode assembly requires explicit final approval')
    if scope in ('final','promotion'):
        require(not ctx['report'].get('asset_rights_pending'),'Unapproved asset rights block final render')
        require(not ctx['report'].get('final_gate_blockers'),'Final editorial prerequisites blocked: '+'; '.join(ctx['report'].get('final_gate_blockers',[])))
    return a

def execute(root,manifest,ctx,approval,run_id,workers):
    a=approval_check(root,ctx,approval,workers);require(isinstance(run_id,str) and ID_RE.fullmatch(run_id),'Run ID must be 1..64 letters/digits/hyphen/underscore');m=ctx['manifest'];bucket=m.get('chapter_id') or m['kind'];rel=f'studio/engine/runs/{m["episode_id"]}/{bucket}/{run_id}';run=path(root,rel,False)
    # Reserve a distinct new directory; never overwrite or clean old runs.
    require(not run.exists(),'Run directory already exists; choose a new run ID');require(not any((root/Path(*Path(rel).parts[:i])).is_symlink() for i in range(1,len(Path(rel).parts)+1)),'Output path cannot contain symlink components');run.mkdir(parents=True,exist_ok=False)
    with (run/'plan.json').open('x',encoding='utf-8') as f:json.dump(ctx['report'],f,indent=2,ensure_ascii=False)
    with (run/'manifest.snapshot.json').open('xb') as f:f.write(manifest.read_bytes())
    if a.get('authorization')=='standing_chapter_preview_grant':
        grant_bytes=approval.read_bytes()
        require(hashlib.sha256(grant_bytes).hexdigest()==a['grant_sha256'],'Owner grant changed after authorization')
        with (run/'grant.snapshot.json').open('xb') as f:f.write(grant_bytes)
        with (run/'approval.snapshot.json').open('x',encoding='utf-8') as f:json.dump(a,f,indent=2,ensure_ascii=False)
    else:
        with (run/'approval.snapshot.json').open('xb') as f:f.write(approval.read_bytes())
    try:
        # Recheck file hashes before any render, protect against stale plans. Concurrent mutation is prohibited.
        for rel,d in ctx['inputs'].items():require(hash_file(path(root,rel))==d,'Input changed after validation: '+rel)
        require(hashlib.sha256(manifest.read_bytes()).hexdigest()==ctx['report']['fingerprint_material']['manifest_sha256'],'Manifest changed after validation')
        if a.get('authorization')=='standing_chapter_preview_grant':
            require(hash_file(approval)==a['grant_sha256'] and hash_file(path(root,a['script_path']))==a['script_sha256'],'Owner grant or approved script changed before render')
        if ctx.get('sample'):
            ss=ctx['sample'];sc=next(s for s in m['scenes'] if s['id']==ss['scene_id']);_,result_check=render_scene(sc,0,ctx,run,ss['frames']);result={'sample':result_check,'scope':'visual only; no narration, final join or publication'}
        elif m['kind']=='chapter':result=render_chapter(ctx,run,workers)
        elif m['kind']=='episode':result=render_episode(ctx,run)
        else:result=render_vertical(ctx,run)
        for rel,d in ctx['inputs'].items():require(hash_file(path(root,rel))==d,'Input changed during run: '+rel)
        if a.get('authorization')=='standing_chapter_preview_grant':
            require(hash_file(approval)==a['grant_sha256'] and hash_file(path(root,a['script_path']))==a['script_sha256'],'Owner grant or approved script changed during render')
        report={'status':'rendered_needs_review','kind':m['kind'],'episode_id':m['episode_id'],'chapter_id':m.get('chapter_id'),'scope':a['scope'],'fingerprint':ctx['fingerprint'],'run_directory':canonical(root,run),'result':result,'note':'Objective stream/frame checks only. Human canon, rights, visual playback, subtitle/audio alignment and final approval are still required. No publication performed.'}
        if a.get('authorization'):report['authorization']={k:a[k] for k in ('authorization','grant_path','grant_sha256','script_sha256','expires_at')}
        with (run/'report.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False)
        return report
    except Exception as e:
        with (run/'failure.json').open('x',encoding='utf-8') as f:json.dump({'status':'failed','error':str(e),'preserved_run':canonical(root,run)},f,indent=2)
        raise EngineError(f'Render failed; preserved run {canonical(root,run)}: {e}') from e

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT);sub=ap.add_subparsers(dest='command',required=True)
    for k in ('validate','plan','render','sample-plan','sample'):
        p=sub.add_parser(k);p.add_argument('manifest',help='workspace-relative JSON manifest')
        if k in ('sample-plan','sample'):
            p.add_argument('--scene',required=True);p.add_argument('--frames',type=int,required=True)
        if k in ('render','sample'):p.add_argument('--approval',required=True,help='owner fingerprint receipt or designated standing chapter preview grant');p.add_argument('--run-id',required=True);p.add_argument('--workers',type=int,default=1);p.add_argument('--execute',action='store_true',required=True,help='explicitly execute within actual owner authorization')
    args=ap.parse_args(argv);r=args.root.resolve()
    try:
        mp=path(r,args.manifest);ctx=validate(r,mp)
        if args.command in ('sample-plan','sample'):ctx=with_sample(ctx,args.scene,args.frames)
        if args.command in ('render','sample'):integer(args.workers,'workers',1,4);out=execute(r,mp,ctx,path(r,args.approval),args.run_id,args.workers)
        else:out=dict(ctx['report'],status='planned_no_execution' if args.command in ('plan','sample-plan') else 'validated',next_action='Review evidence and validate owner authorization (exact receipt or eligible standing chapter preview grant); no files written.')
        print(json.dumps(out,indent=2,ensure_ascii=False));return 0
    except (EngineError,OSError,ValueError,TypeError,KeyError,AttributeError,IndexError) as e:print(json.dumps({'status':'blocked','error':str(e)},ensure_ascii=False),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
