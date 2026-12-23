# Genshin Story Studio — v3 reusable media engine

**Portable hybrid ChatGPT + OpenCode workspace upgrade for Laplace.** New independent JSON-driven chapter renderer, complete episode assembler, chapter-based vertical promotion renderer and source-aware operating rules. Original Episode 1 prologue is protected; import its actual approved export only. All previous specialist roles, roadmap and knowledge graph, read-only script inventory and old production blueprint remain available.

## Start here
- [Engine operator guide](studio/engine/README.md): setup, chapter, sample, render, assembly, and TikTok/Reels commands.
- [Masterplan](studio/engine/MASTERPLAN.md): project goals, exhaustive source coverage, editorial hierarchy, weekly YouTube-first release and hybrid collaboration.
- [Manifest fields](studio/engine/SCHEMA.md) and four JSON templates under `studio/engine/templates/`.
- [Legacy pipeline audit](studio/pipeline/INTEGRATION.md): 65 inspected source scripts, risks and prologue settings (v2; old code remains read-only).
- [Verification](TEST_RESULTS.md).

## Install safely
Extract outside the actual existing OpenCode project. From the extracted folder, replace the example path with your actual project root:

```powershell
python install.py --target "D:\YourActualProject"
python install.py --target "D:\YourActualProject" --apply
```

The first command is dry run. The second copies only absent files; existing files, code, audio, renders, configurations and state are skipped if different. Review conflicts and manually select **studio-engine-director** in a new OpenCode session. A fresh installation uses this primary by default. Prior `studio-director` and `studio-pipeline-director` remain as legacy fallback profiles. Existing OpenCode version/model selection and subagent discovery still need a local smoke test. No settings are changed on your PC by this ZIP alone.

Requirements: Python 3.11+, FFmpeg with libx264/AAC and ffprobe, libass/subtitles filter only for caption burning, Pillow for generated title cards. No dependency installation, downloading, auto-credit or publication. Reuse Qwen3-TTS approved narration. Full lore archive and authoritative rulebook must be supplied before final production; only private preview/technical planning is allowed otherwise.

## First OpenCode prompt

```
Start Genshin Story Studio v3 for s01-a01-e01 / p01 (Chapter I — The People Beneath the Fog).
Read studio/engine/MASTERPLAN.md, README.md, SCHEMA.md, AGENTS.md, studio/OPERATING_RULES.md, current episode manifest and existing source rules.
Preserve p00 and its existing original timeline, inputs, scripts, cache and prologue export. Do not re-render p00.
Inspect actual local project, approved Chapter I narration WAV, script, sources and available assets. Reconcile the existing source inventory and actual titles with the owner. Use the new manifest-driven engine for Chapter I; create a DRAFT spec with exact verified paths/durations/source references, not fabricated files or facts. Delegate independent READ-ONLY checks as available, max 2 AI subagents.
Run engine.py validate/plan, report blockers and exact fingerprint, and request approval for a small scene sample. No installs, regeneration, final render, source overwrites, paid services or publishing. Do not automatically approve anything.
After all chapters are reviewed, assemble the complete episode including the original approved prologue by SHA. The strategy remains one full YouTube episode weekly, then chapter-based TikTok/Reels with actual YouTube link.
```

## Local commands
From actual project root (create real specs first using template):

```powershell
python studio/tools/studio.py status s01-a01-e01
python studio/tools/pipeline.py inspect
python studio/tools/engine.py plan studio/engine/specs/s01-a01-e01/p01.json
```

See the operator guide for sample and render approval, assembly and vertical commands. Existing prologue is locked from new chapter renders. An imported prologue may be normalized/reencoded in a **new** episode assembly derivative, not modified at source. Generic FFmpeg engine supports shot-level effects but not every specialized legacy prologue visual/sound algorithm; do not promise pixel-identical results. No actual local media was available for this build; tests use synthetic media and do not certify full production quality.
