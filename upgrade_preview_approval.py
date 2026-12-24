#!/usr/bin/env python3
"""Owner-run targeted approval upgrade; dry-run default. No production files changed."""
from pathlib import Path
import argparse, datetime as dt, hashlib, json, os, sys

ROOT=Path(__file__).resolve().parent
FILES=(
 'studio/tools/engine.py','studio/tools/activate_preview_grant.py','studio/engine/PREVIEW_GRANTS.md',
 'studio/engine/templates/preview-grant.template.json','studio/engine/README.md','studio/engine/SCHEMA.md',
 'AGENTS.md','studio/OPERATING_RULES.md','.opencode/agents/studio-engine-director.md','.opencode/opencode-swarm.json',
)
def normalized(b):return b.replace(b'\r\n',b'\n')
def digest(b):return hashlib.sha256(normalized(b)).hexdigest()

def profile_merge(old,base,new):
    """Preserve a locally reconciled permission front matter, replace only known policy paragraphs."""
    old=normalized(old).decode('utf-8');base=normalized(base).decode('utf-8');new=normalized(new).decode('utf-8')
    marker='\n---\n# OpenCode — video execution only'
    if marker not in old or marker not in base or marker not in new:raise ValueError('Unknown local primary agent profile (cannot safely merge)')
    oh,ob=old.split(marker,1);bh,bb=base.split(marker,1);nh,nb=new.split(marker,1)
    if ob.strip() not in (bb.strip(),nb.strip()):raise ValueError('Local agent body differs; review manually instead of overwriting')
    # Only add the new deny rules, preserve every existing local front-matter rule.
    anchor='  - action: "subagent"\n    resource: "*"\n    effect: "deny"'
    snippet=nh[nh.index('  - action: "shell"\n    resource: "*activate_preview_grant.py*"'):nh.index(anchor)]
    if snippet not in oh:
        if anchor not in oh:raise ValueError('Missing permission insertion anchor; review local agent manually')
        oh=oh.replace(anchor,snippet+anchor,1)
    return (oh+marker+nb).encode('utf-8')

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--target',type=Path,required=True);ap.add_argument('--apply',action='store_true')
    a=ap.parse_args();target=a.target.resolve()
    if not target.is_dir() or target==ROOT or target.is_relative_to(ROOT) or ROOT.is_relative_to(target):ap.error('Select separate existing production workspace')
    if not (target/'studio/config/project.json').is_file():ap.error('Not an existing Studio workspace')
    spec=json.loads((ROOT/'upgrade_preview_approval_manifest.json').read_text(encoding='utf-8'))
    if set(spec['files'])!=set(FILES):ap.error('Upgrade manifest file set mismatch')
    changes=[];conflicts=[]
    for rel in FILES:
        dest=target/rel;src=ROOT/rel;meta=spec['files'][rel]
        if any((target/Path(*Path(rel).parts[:i])).is_symlink() for i in range(1,len(Path(rel).parts)+1)):conflicts.append(rel+': symlink');continue
        b=src.read_bytes()
        if digest(b)!=meta['new']:conflicts.append(rel+': repository upgrade bytes changed');continue
        prior=dest.read_bytes() if dest.is_file() else None
        if prior is not None and digest(prior)==meta['new']:print('IDENTICAL',rel);continue
        if prior is not None and digest(prior)==meta['base']:changes.append((dest,prior,b));print('UPDATE',rel);continue
        if prior is None and meta['base'] is None:changes.append((dest,None,b));print('ADD',rel);continue
        if rel=='.opencode/agents/studio-engine-director.md' and prior is not None:
            try:
                merged=profile_merge(prior,spec['old_primary_profile'].encode('utf-8'),b)
                if normalized(prior)==normalized(merged):print('IDENTICAL LOCAL MERGE',rel);continue
                changes.append((dest,prior,merged));print('MERGE ONLY KNOWN APPROVAL RULES',rel);continue
            except ValueError as exc:conflicts.append(rel+': '+str(exc));continue
        conflicts.append(rel+': unexpected local content; not overwritten')
    if conflicts:
        print('BLOCKED — no files changed:',*conflicts,sep='\n');return 2
    print(('APPLY' if a.apply else 'DRY RUN')+': '+str(len(changes))+' planned files')
    if not a.apply or not changes:return 0
    backup=target/'_work'/'studio-v3'/('approval-upgrade-backup-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    if any((target/p).is_symlink() for p in ('_work','_work/studio-v3')):raise ValueError('Backup path contains symlink')
    # Recheck every destination before making the first change.
    for dest,prior,b in changes:
        if (dest.read_bytes() if dest.is_file() else None)!=prior:raise ValueError('Concurrent local change: '+str(dest))
    backup.mkdir(parents=True,exist_ok=False)
    for dest,prior,b in changes:
        if prior is not None:
            q=backup/dest.relative_to(target);q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(prior)
    written=[]
    try:
        for dest,prior,b in changes:
            dest.parent.mkdir(parents=True,exist_ok=True)
            tmp=dest.with_name(dest.name+'.preview-upgrade.tmp')
            with tmp.open('xb') as f:f.write(b)
            tmp.replace(dest);written.append((dest,prior))
        print('Installed approval-only update. Backups:',backup)
        print('Restart OpenCode. No source, media, chapter manifest, masterplan or prologue changed.')
    except OSError:
        for dest,prior in reversed(written):
            if prior is None:dest.unlink()
            else:dest.write_bytes(prior)
        raise
    return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError) as exc:print('Upgrade stopped:',exc,file=sys.stderr);raise SystemExit(2)
