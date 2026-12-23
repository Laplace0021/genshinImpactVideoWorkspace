#!/usr/bin/env python3
"""Non-destructive overlay into an existing OpenCode project. Dry-run by default."""
from pathlib import Path
import argparse, hashlib, shutil, sys
ROOT=Path(__file__).resolve().parent

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def files():
    for base in ('studio','.opencode','references','templates'):
        yield from (p for p in (ROOT/base).rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith('.pyc'))
    for name in ('AGENTS.md','STYLE_BLUEPRINT.md','opencode.json'):
        yield ROOT/name

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--target',type=Path,required=True);p.add_argument('--apply',action='store_true');args=p.parse_args(argv)
    target=args.target.resolve()
    if not target.is_dir():p.error('Target must be an existing project directory')
    if target==ROOT or target.is_relative_to(ROOT) or ROOT.is_relative_to(target): p.error('Extract kit outside target; source and target must not overlap')
    add=[];same=[];conflict=[]
    for src in files():
        rel=src.relative_to(ROOT);dst=target/rel
        if any((target/Path(*rel.parts[:n])).is_symlink() for n in range(1,len(rel.parts)+1)) or not dst.resolve().is_relative_to(target):
            conflict.append((rel,'symlink or external path'));continue
        if rel==Path('opencode.json') and (target/'opencode.jsonc').exists():
            conflict.append((rel,'existing opencode.jsonc; manually merge desired instructions/default_agent if appropriate'));continue
        if dst.exists():
            if dst.is_file() and digest(src)==digest(dst):same.append(rel)
            else:conflict.append((rel,'existing different file; skipped'))
        elif any(parent.exists() and not parent.is_dir() for parent in dst.parents if parent.is_relative_to(target)):
            conflict.append((rel,'parent is not a directory'))
        else:add.append((src,dst,rel))
    print(f'{"APPLY" if args.apply else "DRY RUN"}: {len(add)} new, {len(same)} identical, {len(conflict)} conflicts')
    for _,_,rel in add:print('ADD',rel)
    for rel,why in conflict:print('KEEP',rel,'—',why)
    if args.apply:
        for src,dst,rel in add:
            dst.parent.mkdir(parents=True,exist_ok=True)
            # Exclusive create prevents racing overwrite.
            with src.open('rb') as i,dst.open('xb') as o:shutil.copyfileobj(i,o)
        print('New files copied. No existing file overwritten. Review conflicts before starting.')
    else:print('No files changed; rerun with --apply after review.')
    if any(str(r)=='AGENTS.md' for r,_ in conflict):print('Existing AGENTS.md preserved: manually add a link to studio/OPERATING_RULES.md and reconcile project rules.')
    if any(str(r)=='opencode.json' for r,_ in conflict):print('Existing config preserved: select studio-engine-director manually and review merge instructions in README.')
    return 0
if __name__=='__main__':raise SystemExit(main())
