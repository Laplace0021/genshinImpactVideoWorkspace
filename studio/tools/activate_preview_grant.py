#!/usr/bin/env python3
"""Owner-only interactive activation. Never invoke this through a video agent."""
import argparse, datetime as dt, hashlib, json, sys
from pathlib import Path
import engine as E

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest',help='workspace relative, validated authentic candidate manifest')
    ap.add_argument('draft',help='workspace relative, reviewed inactive grant draft')
    a=ap.parse_args(); root=E.ROOT
    try:
        E.require(sys.stdin.isatty(),'Run manually in an interactive owner terminal, not through an agent')
        draft=E.read_json(E.path(root,a.draft));E.require(isinstance(draft,dict) and draft.get('approved') is False,'Expected inactive draft (approved:false)')
        ctx=E.validate(root,E.path(root,a.manifest));m=ctx['manifest']
        date=dt.datetime.now(dt.timezone.utc)
        draft.update(approved=True,recorded_at=date.isoformat(),expires_at=(date+dt.timedelta(days=14)).isoformat())
        E.nonempty(draft.get('owner_reference'),'An actual owner decision reference is required in the draft')
        dest=root/f"studio/engine/specs/{m['episode_id']}/{m['chapter_id']}-owner-preview-grant.local.json"
        E.require(not dest.exists(),'Existing owner grant: review or revoke it personally before creating another')
        raw=(json.dumps(draft,indent=2,ensure_ascii=False)+'\n').encode()
        E.preview_grant_check(root,ctx,draft,dest,1,hashlib.sha256(raw).hexdigest())
        print('PRIVATE PREVIEW ONLY — NO PUBLIC RELEASE RIGHTS OR FINAL APPROVAL')
        print(json.dumps(draft,indent=2,ensure_ascii=False))
        print('Confirm that each listed source and usage basis actually covers the stated scope. No separate legal rights are implied.')
        E.require(input('Type APPROVE PRIVATE PREVIEW to activate the 14-day grant: ').strip()=='APPROVE PRIVATE PREVIEW','Owner declined')
        # Repeat validation after the real decision, protect against input drift.
        current=E.validate(root,E.path(root,a.manifest));E.require(current['fingerprint']==ctx['fingerprint'],'Plan changed during owner review')
        E.preview_grant_check(root,current,draft,dest,1,hashlib.sha256(raw).hexdigest())
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('xb') as f:f.write(raw)
        print('Activated',E.canonical(root,dest),'(local only; no final/episode gates changed)')
        return 0
    except (E.EngineError,OSError,ValueError,TypeError,KeyError,EOFError) as exc:
        print('Blocked:',exc,file=sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
