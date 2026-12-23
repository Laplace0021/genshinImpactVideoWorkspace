# Shared GitHub workspace — Hybrid v3

This private repository is the shared **versioned control plane** for Laplace's Genshin Story Studio. It contains the Hybrid v3 kit, masterplan, agents, schemas, templates, and tests. The existing local production project is the execution workspace; its prologue, legacy scripts and media are not tracked here. GitHub access does not connect ChatGPT to the local OpenCode terminal or its live filesystem.

## Initial connection (Windows PowerShell)

1. Before proceeding, close active render jobs if necessary and make a separately stored backup of the existing local production folder and approved prologue export. Do not move, delete, rename or regenerate the prologue. Record its actual SHA-256 with `Get-FileHash -Algorithm SHA256 -LiteralPath <actual-prologue-file>`.
2. Clone into a **separate sibling directory**, never into the existing project and never over local files. Example (change the local project path if incorrect):

```powershell
Set-Location "$HOME\Documents"
git clone https://github.com/Laplace0021/genshinImpactVideoWorkspace.git
Set-Location "$HOME\Documents\genshinImpactVideoWorkspace"
git status --short
git log -1 --oneline
$project = "$HOME\Documents\shortVideo"
Test-Path -LiteralPath $project
python install.py --target "$project"
```

The last command is a dry run, with no writes. Stop if the path is wrong, Git authentication fails, or any conflicts require review. Use the normal approved GitHub credential flow; never paste keys into a file or into chat. The clone must be outside the actual project.

3. Only after confirming path and dry-run results:

```powershell
python install.py --target "$project" --apply
Set-Location $project
python studio/tools/studio.py status s01-a01-e01
opencode
```

The installer creates absent files only. It preserves existing AGENTS.md, opencode.json/jsonc, scripts, manifests and media when they differ. Reconcile conflicting instructions/configuration with the owner; do not overwrite to force a match. In OpenCode select `studio-engine-director`, and confirm the local model and specialist discovery. If installing into v1/v2, confirm v3 engine paths and primary profile were added. Compare the original prologue SHA-256 again before any production.

4. OpenCode first prompt (edit the shared clone path if needed):

> Read existing project instructions and the shared masterplan in the sibling Git clone (studio/engine/MASTERPLAN.md, studio/roadmap, and GITHUB_SYNC.md). Local masterplan/manifest/state must be reconciled, not replaced. Use studio-engine-director. Inventory s01-a01-e01 Chapter I / p01; inspect actual approved WAV, source rules, local source inventory and files read-only. Protect p00 and every existing legacy file. Report exact paths, hash of the approved prologue if it exists, differences, missing sources, model/agent availability and next gate. Do not re-render p00, overwrite existing files, generate media, self-approve or upload. No paid services. Use plan/validate only until owner approvals. Deliver the next reviewed handoff and report the local Git clone's commit.

## Future synchronization

- ChatGPT and OpenCode share committed text through this private Git repository; this is not a live mirror and does not share local sessions, credentials or files automatically.
- Before a new work session, in the **sibling clone** use `git status --short`, then (only with a clean working tree) `git pull --ff-only`, then inspect the changes with `git log -1 --oneline` and the relevant file diff. Stop on divergence or local uncommitted work. Do not reset, force-push or overwrite.
- Use the safe installer dry run for newly added files. For changes to already-present local files, review a diff and apply only the selected approved changes in the actual production workspace. Retain user work. Reconcile conflicts manually. The installer intentionally refuses to upgrade different existing files automatically.
- Use a new branch for nontrivial edits. Copy only explicitly reviewed small text handoffs, specs, records and source-backed scripts from the actual project into the clone. Review `git status` and staged diff, stage explicit paths, commit and push the branch with owner approval. Pull request review before merging substantial changes. Never stage the entire original folder or commit credentials, raw media, the source ZIP, local models, legacy work, renders/cache, or full private source transcripts. Ignore rules are a guardrail, not a guarantee; review staged files.
- Use per-episode paths and versioned handoff packets. Do not upload machine-specific absolute paths, sensitive data or unapproved source text. Record current repository commit and actual local manifest revision; acknowledge state may differ.
- Full lore archive and authoritative canon rules remain local, need inspection/review, and are not represented as verified by this repository. Follow existing source requirements before final production.

## Fixed editorial and preservation rules

Read [masterplan](studio/engine/MASTERPLAN.md), [project config](studio/config/project.json), [master map](studio/roadmap/MASTER_MAP.md), [world timeline](studio/roadmap/WORLD_TIMELINE.md), and [current episode manifest](studio/episodes/s01-a01-e01.json). Season → Arc → Episode → Chapter; original immersive English lore storytelling, canon cutoff v7.1 until approved update; every lore-bearing description in coverage; Qwen3-TTS Narrator V3 existing audio; one reviewed full YouTube episode weekly as target, then chapter-based TikTok and Instagram Reels linking to verified full episode; no auto publication or paid ads. Episode 1 p00 is immutable/read-only, p01 is the next work. Assemble only from approved existing prologue export(s) and reviewed new parts. No generated media in Git.

All 75 original Hybrid v3 kit files are preserved unchanged. This guide and .gitignore are additions for Git collaboration. Local installation and actual production quality require independent verification.
