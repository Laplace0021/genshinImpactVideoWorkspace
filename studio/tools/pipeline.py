#!/usr/bin/env python3
"""Static inspection and dry-run command planning for the uploaded prologue engine.
Never imports the user's render scripts, writes media, executes a render, or publishes.
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, importlib.util, json, re, shutil, sys
from pathlib import Path

DEFAULT_ROOT=Path(__file__).resolve().parents[2]
BASELINE='studio/pipeline/observed_baseline.json'
class PipelineError(Exception): pass

def safe(root:Path, rel:str)->Path:
    p=Path(rel)
    if p.is_absolute() or '..' in p.parts:raise PipelineError(f'Not a workspace-relative path: {rel}')
    q=(root/p).resolve()
    if not q.is_relative_to(root.resolve()):raise PipelineError(f'Path escapes workspace: {rel}')
    return q

def digest(path:Path)->str:
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def load(root):
    return json.loads(safe(root,BASELINE).read_text(encoding='utf-8'))

def file_result(root,rel,expected=None):
    try:
        p=safe(root,rel);present=p.is_file() and p.stat().st_size>0
        status='present' if present else 'missing_or_empty'
        info={'path':rel,'status':status}
        if present:
            info['size_bytes']=p.stat().st_size
            if expected:
                info['sha256']=digest(p);info['expected_sha256']=expected
                info['status']='matches_uploaded_source' if info['sha256'].lower()==expected.lower() else 'changed_since_upload'
        return info
    except (OSError,PipelineError) as e:return {'path':rel,'status':'blocked','error':str(e)}

def env_status():
    modules={}
    for mod in ('cv2','numpy','PIL','torch','whisper'):
        try:modules[mod]=importlib.util.find_spec(mod) is not None
        except (ImportError,ValueError):modules[mod]=False
    return {'python':sys.version.split()[0],'modules':modules,'executables':{x:shutil.which(x) for x in ('ffmpeg','ffprobe','opencode')}}

def inspect(root, baseline, verbose=False):
    p=baseline['prologue'];scripts=baseline['expected_scripts_dir']
    checks=[dict(file_result(root,f'{scripts}/{entry["name"]}',entry['sha256']),name=entry['name'],role=entry['role']) for entry in baseline['scripts']]
    critical={e['name']:e['status'] for e in checks if e['name'] in (p['renderer'],p['timeline'])}
    assets=[file_result(root,path) for path in p['renderer_assets']]
    audio=file_result(root,p['narration_path'],p['expected_narration_sha256'])
    mix=file_result(root,p['mix_path']);transcript=file_result(root,p['transcript_path'])
    env=env_status();warnings=[]
    for n,v in critical.items():
        if v!='matches_uploaded_source':warnings.append(f'{n}: {v}; inspect/re-audit local changes before planning')
    if len(critical)!=2:warnings.append('Baseline lacks renderer or timeline')
    for a in assets:
        if a['status']!='present':warnings.append(f'Asset missing/blocked: {a["path"]}')
    for n in ('cv2','numpy','PIL'):
        if not env['modules'].get(n):warnings.append(f'Python module not found: {n}')
    for n in ('ffmpeg','ffprobe'):
        if not env['executables'].get(n):warnings.append(f'Executable not found: {n}')
    stats={k:sum(c['status']==k for c in checks) for k in sorted({c['status'] for c in checks})}
    full_blockers=list(warnings)
    if audio['status']!='matches_uploaded_source':full_blockers.append('Original narration absent or different from hash expected by build_audio_full.py; do not regenerate or silently substitute')
    if mix['status']!='present':full_blockers.append('Mastered prologue mix missing; review existing build_audio_full.py before producing a new derivative')
    return {'scope':'Episode 1 PROLOGUE only; not the complete Episode 1','observed_timeline':{k:p[k] for k in ('observed_title','timeline_seconds','narration_seconds','tail_seconds','fps','frames','width','height')},'script_count':len(checks),'script_status_counts':stats,'critical_scripts':critical,'scripts':checks if verbose else [c for c in checks if c['status']!='matches_uploaded_source'],'assets':assets,'narration':audio,'mix':mix,'transcript':transcript,'environment':env,'sample_blockers':warnings,'full_preview_blockers':full_blockers,'note':'Static hashes/files/module availability only. No media played or decoded, rights verified, agent runtime tested, or approval granted.'}

def probe_argv(path):
    return ['ffprobe','-v','error','-select_streams','v:0','-count_packets','-show_entries','stream=codec_name,width,height,r_frame_rate,nb_read_packets,duration','-of','json',path]

def plan(root,baseline,kind,run_id,start_frame,frame_count,frames_per_chunk,workers,burn_subs):
    p=baseline['prologue'];audit=inspect(root,baseline);blockers=audit['sample_blockers' if kind=='sample' else 'full_preview_blockers']
    if blockers:return {'status':'blocked','kind':kind,'blockers':blockers,'executed':False}
    if not run_id:run_id=dt.datetime.now(dt.timezone.utc).strftime('run-%Y%m%dT%H%M%S%fZ')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}',run_id):raise PipelineError('run-id must be 1–64 letters/digits/underscore/hyphen')
    run=f'studio/pipeline/runs/{run_id}'
    if safe(root,run).exists():raise PipelineError('Run folder exists: choose a new run ID; no resume/overwrite allowed')
    total=p['frames'];fps=p['fps'];script=f'{baseline["expected_scripts_dir"]}/{p["renderer"]}'
    if not 1<=workers<=8:raise PipelineError('Workers must be 1..8; start at 1 and benchmark')
    if kind=='sample':
        if not 1<=frame_count<=120 or not 0<=start_frame<total or start_frame+frame_count>total:raise PipelineError('Sample must be 1–120 frames within prologue')
        ranges=[(start_frame,start_frame+frame_count)];workers=1
    else:
        if not 1<=frames_per_chunk<=total:raise PipelineError('Invalid frames per chunk')
        ranges=[(a,min(a+frames_per_chunk,total)) for a in range(0,total,frames_per_chunk)]
        if len(ranges)>100:raise PipelineError('Use at least 1/100 of the timeline per chunk (100 chunks max)')
    jobs=[]
    for i,(a,b) in enumerate(ranges):
        name='sample.mp4' if kind=='sample' else f'chunk_{i:03d}.mp4';path=f'{run}/{name}'
        argv=[sys.executable,script,'--out',path,'--t0',f'{a/fps:.6f}','--t1',f'{b/fps:.6f}','--subs' if burn_subs else '--no-subs']
        jobs.append({'index':i,'start_frame_inclusive':a,'end_frame_exclusive':b,'expected_frames':b-a,'expected_seconds':round((b-a)/fps,6),'output':path,'render_argv':argv,'verify_argv':probe_argv(path)})
    report={'status':'dry_run','kind':kind,'episode_id':p['episode_id'],'part_id':p['part_id'],'scope':'prologue preview only','executed':False,'working_directory':str(root),'new_run_directory':run,'parallel_workers_requested':workers,'burn_subtitles':burn_subs,'environment_overrides':{'CV_THREADS':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'},'jobs':jobs,'required_review':['Owner authorizes exact run and source/asset use before executing.', 'Recheck local code hashes, input asset hashes and new directory absence; reserve directory exclusively. Never run another writer in it.', 'Run each argv as a separate simple command; set working directory to project root. Do not bypass the shell scanner.','Verify process exit, actual frame count, codec, size, FPS and playback. On failure preserve outputs and logs; allocate a new run directory.','Do not use fixed-cache legacy parallel/resume scripts or mistake this preview for a complete episode.']}
    if kind=='full':
        picture=f'{run}/picture.mp4';output=f'{run}/prologue_preview.mp4'
        report.update(concat_list_path=f'{run}/concat.txt',concat_list_text=''.join(f"file '{Path(j['output']).name}'\n" for j in jobs),concat_argv=['ffmpeg','-n','-v','error','-f','concat','-safe','1','-i',f'{run}/concat.txt','-c','copy','-movflags','+faststart',picture],verify_picture_argv=probe_argv(picture),expected_total_frames=total,master_audio_probe_argv=['ffprobe','-v','error','-show_streams','-show_format','-of','json',p['mix_path']],mux_argv=['ffmpeg','-n','-v','error','-i',picture,'-i',p['mix_path'],'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-t',f'{p["timeline_seconds"]:.3f}','-movflags','+faststart',output],final_preview_path=output,verify_mux_argv=['ffprobe','-v','error','-count_packets','-show_streams','-show_format','-of','json',output])
        report['required_review']+=['Before concatenation, all completed chunks must be from this revision, contiguous, verified individually and ordered. Concat list must be inside the new run folder and created exclusively.','Verify the actual mastered mix duration, 48 kHz stereo, narration SHA and sync before mux. The script expects 162 seconds including the closing tail; do not silently trim or pad an unexpected mix.','Review the actual muxed prologue, audio, captions, intentional fades and licensing; record objective QA and obtain human approval. A valid frame count is insufficient.']
    return report

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=DEFAULT_ROOT);sub=ap.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('inspect');i.add_argument('--all',action='store_true',help='show all script checks')
    p=sub.add_parser('plan');p.add_argument('--kind',choices=['sample','full'],required=True);p.add_argument('--run-id');p.add_argument('--start-frame',type=int,default=0);p.add_argument('--frame-count',type=int,default=20);p.add_argument('--frames-per-chunk',type=int,default=486);p.add_argument('--workers',type=int,default=1);p.add_argument('--clean',action='store_true')
    a=ap.parse_args(argv);root=a.root.resolve()
    try:
        b=load(root)
        r=inspect(root,b,a.all) if a.cmd=='inspect' else plan(root,b,a.kind,a.run_id,a.start_frame,a.frame_count,a.frames_per_chunk,a.workers,not a.clean)
        print(json.dumps(r,indent=2,ensure_ascii=False));return 2 if r.get('status')=='blocked' else 0
    except (PipelineError,OSError,ValueError,KeyError,TypeError) as e:print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
