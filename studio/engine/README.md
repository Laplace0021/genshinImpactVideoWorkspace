# Reusable production engine v3 — operator guide

## Overview
The new engine lives at `studio/tools/engine.py`. It is a real Python + FFmpeg production pipeline. All configuration comes from an episode/chapter JSON manifest, not hardcoded Tsurumi paths. It does **not import or modify** any legacy `_work/scripts` code. The original Episode 1 prologue `s01-a01-e01 / p00` is locked out of chapter rendering and must be imported from an actual reviewed prologue export when assembling the full episode. New episodes can render their own prologues normally. The 65-script inventory and old read-only inspection tool remain in `studio/pipeline/`.

Read `MASTERPLAN.md`, the studio operating rules, config, graph and roadmap before starting. This v3 is a complementary engine, not a lore source or autoresearch system. It does not replace your local Qwen3 workflow, Whisper, gameplay capture, title/thumbnail judgment, rights review, canon verification or publication approval. Preserve all legacy scripts, media, reports, render chunks, fonts and source assets. Use existing finished media rather than gratuitous re-rendering. The source corpus and full canon rulebook are still not included.

## Install
Requires Python 3.11+, FFmpeg with libx264, AAC, ffprobe, and libass/subtitles filter only for optional burned captions. Pillow for generated title cards; plain image/video scenes don't need Pillow. No auto installation or network dependencies. Extract v3 *outside* the existing workspace, run from the extracted kit directory:

```powershell
python install.py --target "D:\YourActualProject"
python install.py --target "D:\YourActualProject" --apply
```

Replace path with actual project root. Review dry run first. Installer copies absent files and skips conflicts, including existing `AGENTS.md`, OpenCode config and all existing `studio/episodes` manifests. Select `studio-engine-director` manually in a **new** OpenCode session; the old primary profiles remain as fallback. Fresh installs default to the new profile. If installing into an existing v1/v2 workspace, ensure the newly added files `studio/tools/engine.py`, `studio/engine/`, `.opencode/agents/studio-engine-director.md` are present; don't overwrite local changes to force default selection. No old media paths are modified. Register the full source corpus and actual approved canon file as before.

## 1. Prepare a generic chapter
Use `studio/tools/studio.py new` to create future episode manifests, or use current `studio/episodes/s01-a01-e01.json` for Episode 1. Do not reset earlier work by rebinding unless necessary. Episode 1 p00 is protected; build p01 and then the remaining chapter IDs. Use the actual episode workspace and approved source files (do not infer filenames or timings from the templates).

1. ChatGPT: verify lore against primary sources, prepare chapter script, references/claim ledger, narration guidance and story seeds. Owner approves research and script gates in Studio manifest at current revision. Keep the complete episode chapter list and sequence intact.
2. Qwen3-TTS: provide actual approved WAV, never alter original. Agent inventories exact narration duration with ffprobe, computes required frame count as `ceil(duration_seconds * fps) + narration.start_frame + tail_frames`; extra silent picture tail must be intentional. Use the actual subtitle timing from approved transcript/word timing, not an invented equal split.
3. OpenCode: copy `studio/engine/templates/chapter.template.json` to a new file e.g. `studio/engine/specs/s01-a01-e01/p01.json`. Populate exact asset paths, source/rights notes, scene ranges, cues, voice track and optional music/SFX. Template values are placeholders, not measured assets or a production script. All paths are relative to project root. Assets remain read-only. Include source IDs, reconstructed visuals, and claim IDs per relevant scene.
4. Validate:

```powershell
python studio/tools/engine.py validate studio/engine/specs/s01-a01-e01/p01.json
python studio/tools/engine.py plan studio/engine/specs/s01-a01-e01/p01.json
```

Both are read-only, report measurements, scene counts, input hashes, `final_gate_blockers` and a fingerprint of exact spec + actual media + studio source/gate artifacts + engine code. Resolving unreviewed lore is required before a final chapter render. A preview may have pending asset sources/authority only for private review, never for publishing. The engine cannot determine truth, rights or editorial quality independently.

## 2. Benchmark visual scene (optional but recommended)
For a few frames before a long render:

```powershell
python studio/tools/engine.py sample-plan studio/engine/specs/s01-a01-e01/p01.json --scene scene01 --frames 20
```

This returns a **sample-specific** fingerprint. Use an existing eligible standing preview grant if it explicitly allows samples, or obtain a separate owner receipt from approval.template.json. Do not copy synthetic or placeholder approval. Then:

```powershell
python studio/tools/engine.py sample studio/engine/specs/s01-a01-e01/p01.json --scene scene01 --frames 20 --approval studio/engine/specs/s01-a01-e01/p01-sample-approval.json --run-id p01-sample-r01 --execute
```

The output is the first selected scene frames only, video-only/no mixed audio or transitions/whole-episode claim. Sample checks exact frame count and stream spec and preserves logs. Render only a sample actually fitting in the scene (max 120 frames). Measure real elapsed time and RAM use on your machine; do not promise throughput based on these synthetic tests. Start with one worker; choose at most four after benchmark. Distinguish AI subagents and render workers.

## 3. Render a chapter
Copy `studio/engine/templates/approval.template.json` to a separate approval receipt only once the owner reviewed/authorized the exact `plan` fingerprint. Fill actual `owner_reference` (e.g. dated owner message or decision ID), `recorded_at`, `kind: chapter`, `scope: preview` or `final`. Preview and final are different approvals; never self-approve. Final requires Studio research/script gates approved at current revision, real reviewed sources and claim/production artifacts, chapter editorial review refs, and approved rights for all included assets. Changes to input bytes, scene spec, source config or manifest revision invalidate exact receipts. Replan when things change. A separate scoped standing preview grant can authorize eligible technical revisions without a new receipt; see PREVIEW_GRANTS.md. A generated chapter remains `rendered_needs_review`, not published or fully editorial-QC'd.

```powershell
python studio/tools/engine.py render studio/engine/specs/s01-a01-e01/p01.json --approval studio/engine/specs/s01-a01-e01/p01-approval.json --run-id p01-r01 --workers 1 --execute
```

Output under `studio/engine/runs/s01-a01-e01/p01/p01-r01/` (new ID only):
- individual `scene_0000.mp4` etc, core/bridge pieces for dissolves, verified picture
- `master.mp4`: clean chapter, H.264 video, AAC 48 kHz stereo
- `captions.srt` and optional `captioned.mp4`
- per-step logs, manifest/approval snapshots, plan + report; outputs preserved on failure

Effects are scene-driven and generic: still pan/zoom, video excerpts, resizing/cropping, basic grade, alpha overlays, fades, cross-dissolves with intentional frame overlaps, cards, supplied narration, offset/level-controlled music/SFX, separate captions, optional subtitle burn. Two neighboring shot overlap ranges are blended separately, so joins avoid decoding a giant graph of all shots at once. This preserves the cinematic direction but **is not pixel-identical** to the legacy NumPy/OpenCV compositor (no original specialized procedural fog, lightning/character emissive simulation, subtitle/title typography, or procedural orchestral score). Use authorized prepared RGBA atmospheric/character layers or already-rendered clips for those effects; default generic cards use available font or explicitly approved font asset. A new chapter can reference appropriate existing prepared assets by manifest; don't invent visuals as canon.

The audio mix uses explicit per-track gains, delay, loop settings, 48 kHz resampling, final limiter and verified duration; no automatic speech transcription, ducking or certified LUFS mastering. Review speech clarity, fades, audio levels/peak/LUFS, source order and exact sync using existing appropriate or new episode-aware QC tools. Fixed legacy QA scripts are scoped to old prologue; don't run them on future episodes. 1080p initial target; low-resolution draft allowed by explicit spec approval. Require consistent final media and check full video on playback before release.

## 4. Assemble complete episode WITHOUT modifying prologue
Create `studio/engine/specs/s01-a01-e01/episode.json` from `episode.template.json`. For Episode 1 part `p00`, point to **actual owner-approved existing prologue MP4** (prefer clean master if available, do not pretend burned text can be removed), record its measured SHA-256 and owner review ref. For p01..p09 point at reviewed new chapter masters and caption files as available. In future episodes use their entire approved ordered chapter set. Engine requires exact chapter list and order from `studio/episodes/<ID>.json`; partial compilations fail. Source inputs must include audio+video; original files remain unchanged. Existing prologue is normalized to the common output spec in a newly generated derivative. This may reencode the imported prologue for consistency; original bit-for-bit untouched. If exact stream-copy preservation of prologue video is required, request a separate reviewed assembly strategy instead.

```powershell
python studio/tools/engine.py plan studio/engine/specs/s01-a01-e01/episode.json
python studio/tools/engine.py render studio/engine/specs/s01-a01-e01/episode.json --approval studio/engine/specs/s01-a01-e01/episode-approval.json --run-id episode-r01 --execute
```

Execution requires final approval and recorded Studio research, script, assets, preview and render gates. Normalizes each part in isolation into a video-only intermediate and PCM audio intermediate, joins normalized video and audio in order and muxes AAC once. Original media read-only. Reports exact measured chapter offsets in `report.json`, `episode_master.mp4`, optional combined `episode_captions.srt` with offset captions (flagged partial if a part lacks SRT). Review all parts, transitions, captions, story, audio and final playback; check QC, rightsholder and owner approvals. Publish **one complete episode** to YouTube manually only when approved. No automated upload.

## 5. TikTok/Reels AFTER actual YouTube release
Record actual verified YouTube link, published timestamp and verification ref in Studio episode manifest, with owner-approved `publish_youtube` gate current revision. Use `vertical.template.json`; input may be a clean reviewed chapter master or the exact complete episode master with `source_kind: episode_master` and assembly report path. For the latter, source hash must match report and range must stay within chosen chapter. Use actual measured clip bounds; for chapter source, owner confirms identity. Choose `framing: fit` (black bars, no crop) or `crop` + normalized focus_x/focus_y (substantive per-clip reframing). Optional clip-relative captions and burned derivative. The tool checks local publication record, NOT live online availability; owner/director must verify. Draft CTA and metadata refer to the actual full episode (no fake URL, no automatic paid ads). Each platform requires final review/publish approval.

```powershell
python studio/tools/engine.py plan studio/engine/specs/s01-a01-e01/p01-reel.json
python studio/tools/engine.py render studio/engine/specs/s01-a01-e01/p01-reel.json --approval studio/engine/specs/s01-a01-e01/p01-reel-approval.json --run-id p01-vertical-r01 --execute
```

Approval scope `promotion`; outputs clean `vertical_master.mp4`, optional `vertical_captioned.mp4` and SRT. Use same clean 9:16 source across TikTok and Reels, review visual safe areas with actual phone preview, add planned caption/CTA manually. Track actual analytics. No upload, account connection, external calls or paid promotion.

## 6. Chapter and episode manifest reference
See `SCHEMA.md` and the JSON templates. Each spec should be versioned; never replace source or original prologue files. Keep command invocations simple in OpenCode/PowerShell; do not bypass command scanner. On failure check `failure.json` and per-command logs, fix the spec or source inventory with owner, create a **new** run ID. No auto cache reuse or deletion; manage storage explicitly with owner approval. There is no auto-publish or automatic synchronization to ChatGPT. Use existing Studio handoff and approval records to coordinate. Tests in `tests/test_engine.py` generate small synthetic media; recommended initial local smoke sample before a real 1080p full chapter.

## Routine private chapter previews
See [PREVIEW_GRANTS.md](PREVIEW_GRANTS.md). The standing grant uses the existing render command and never substitutes for final/promotion approvals.
