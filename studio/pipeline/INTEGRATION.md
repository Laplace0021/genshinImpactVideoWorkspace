# Existing OpenCode media pipeline integration

## Scope proven by static inspection

The supplied `scripts.zip` contains 65 Python source files and two Python 3.13 bytecode cache files. Every source parsed as Python; no user production script was executed. The scripts expect to live in `_work/scripts/` beneath the existing project root, **not** at a separate root-level `scripts/` path. The actual workspace tree, media, transcript, approved source notes, existing config, original `canon-rules.md` and lore corpus were not in the archive. See `observed_baseline.json` and `script_inventory.csv` for exact snapshots and per-tool risk mapping.

The active `timeline.py` states Episode 01 **Prologue: A Land Beyond the Mist**, 162 s, 4860 frames, 1920×1080 at 30 fps, 157.92 s narration plus 4.08 s closing tail. It has 28 labelled shots, 11 distinct plate filenames, layered fog, two character cutouts, titles and subtitle cues. These are source-code settings only, not measurement of an existing export. The previous Studio manifest called the prologue “The Island That Time Forgot”; do not rename audio or revise approved script without Laplace confirming. `timeline_ch1_prototype.py` describes an older 58.6 s excerpt prototype; it is not a finished full Chapter I. No other complete chapters or general timeline engine were provided.

## Responsibilities and integration order

| Step | Existing script(s) | Responsible specialist | Dependency / cautions |
|---|---|---|---|
| Inventory | pipeline.py inspect; existing `final_manifest.py`, `scan_references.py` | project-coordinator | inspect paths, actual files, source archive and hashes; no automatic imports |
| Transcription | `transcribe_full.py` | audio-director | supplied narration WAV, existing timestamps preferred; Whisper may require model download; never regenerate source |
| Timeline | `timeline.py`, `check_timeline_full.py` | story-director + QC | exact approved script and word timings; static prologue settings, not canonical proof |
| Asset preparation | `prepare_assets.py`, `prep_characters.py`, `prep_thunderbird.py` | visual-director | actual assets, provenance, rights; do not crop or omit attribution to hide owner; preserve originals; fixed outputs |
| Subtitles | `build_subtitles_full.py`, `check_timeline_full.py` | audio-director + QC | timeline cues + actual transcript, output filenames fixed |
| Audio | `build_audio_full.py`, `qa_audio_full.py` | audio-director | expected SHA of `episode1prologue.wav`, fixed 48 kHz derivatives; code targets -16 LUFS/-1.5 dBTP; validate actual output, avoid unnecessary remaster |
| Visual preview | `render_video.py --stills / --out / --t0 / --t1 / --subs` | visual-director | approved asset files, new output paths; renderer creates video only |
| Parallel preview | `pipeline.py plan --kind full` using existing renderer | director | separate per-run paths, approved CPU/RAM budget, exact chunk/concat checks; plan, not auto execution |
| Mux & QC | planned FFmpeg concat/mux, `qa_video_full.py`, `qa_av_sync_full.py`, `extract_encoded_rev2.py` | QC | verify actual playback, timing/consecutive frames and source rights; QA scripts may write fixed reports; do not mistake prologue QA for full episode QC |
| Vertical edits | not found in supplied scripts | social-manager + visual-director | separate 9:16 edit after actual full YouTube episode is live; no auto-publishing |

The single writer remains the primary agent. Specialists may concurrently inspect independent evidence and propose reports, but only the director executes approved local commands. AI subagents are distinct from FFmpeg worker processes.

## Important issues discovered

1. **Hard-coded scope**: `render_video.py`, `build_audio_full.py`, `check_timeline_full.py`, subtitle builders and QA scripts depend on the current prologue `timeline.py` and `episodes/ep01-tragedy-of-ruu-and-thunderbird/exports`. Changing title or episode path in the Studio manifest will not change these scripts. New parts require a reviewed generalized or chapter-scoped timeline/asset contract; do not replace the active timeline silently.
2. **Legacy naming is misleading**: `build_audio.py`, `build_subtitles.py`, `render_parallel.py`, `check_subtitle_sync.py` and older QA tools were written for the prototype, but often import the current `timeline.py` rather than `timeline_ch1_prototype.py`. Old fixed 58.6 s output names and current 162 s settings can disagree. Quarantine from automated current use; do not delete.
3. **Cache collisions**: `render_parallel_full.py` writes `_work/render/chunks_prologue`, removes existing selected files, and uses `ffmpeg -y`. `--resume` only tests frame count, not code, scene settings, subtitle mode, asset or revision hashes. `render_revision_pieces.py` assumes exact prior 10×486 layout, fixed affected ranges and reusable old chunks; default 8 workers. It checks new pieces and final frame total, not old chunks' provenance or exact contents. Never mix stale cached chunks or run these scripts simultaneously. New planner uses separate directories and no cache reuse. Do not discard valuable old intermediates.
4. **Resource limits**: current engine decodes/composites plates, many full-resolution arrays/overlays, fog, subtitles and character effects in Python per frame. Each renderer process initializes its own data. CPU/RAM usage may grow with worker count; x264 can use additional threads. Benchmark a plain and complex shot, start with one worker, and measure actual RSS/throughput before 2+ workers. Do not assume five workers are faster or that real AI agents will accelerate encoding.
5. **Existing audio protections**: `build_audio_full.py` and `qa_av_sync_full.py` encode the expected original WAV SHA-256. Verify locally; never change that expected hash to hide substitution. Code expects procedural music/SFX and 48 kHz derivatives; actual audio quality is unverified here.
6. **Network/rights**: asset retrieval scripts query a wiki and download candidate images; authorization and licensing must be confirmed separately. Review credit/watermark requirements before creating derivatives. Whisper can download models. No paid calls or network access by default.
7. **Portability**: two older checks have absolute Windows paths (and `check_fonts.py` a Windows-relative path). Inspect and adapt only in a reviewed revision. No credentials, project config, source media or full lore archive were supplied.

## New non-mutating planning tool

From existing project root:

```powershell
python studio/tools/pipeline.py inspect
python studio/tools/pipeline.py inspect --all
```

This hashes each local `_work/scripts/*.py` corresponding to the supplied baseline, checks required asset paths and exact expected narration hash, and reports module/executable availability. Changed files are *not* corruption by default; they are local revisions to inspect. The planner refuses a command plan when renderer/timeline drift or missing assets/dependencies are detected. It never executes source scripts or touches files.

Sample exactly 20 frames from the complex S23 region (136 s):

```powershell
python studio/tools/pipeline.py plan --kind sample --start-frame 4080 --frame-count 20 --run-id s23-test-01
```

Plain scene sample (97.5 s):

```powershell
python studio/tools/pipeline.py plan --kind sample --start-frame 2925 --frame-count 20 --run-id plain-test-01
```

Output is JSON command **plan**, not a render. After approval, the director creates an exclusive new run folder, executes the returned argv as simple separate commands, measures elapsed time and real memory use, and verifies frame counts. Never reuse a run ID. Shell parser refusal: use a simple supported command or ask, never bypass. The sample is video-only and intentionally not a final render.

After inspecting prerequisites and receiving approval for a prologue preview, plan 10 chunks with 1 worker initially (change only after benchmark):

```powershell
python studio/tools/pipeline.py plan --kind full --frames-per-chunk 486 --workers 1 --run-id prologue-preview-r01
```

Plan returns per-chunk render and ffprobe commands, expected frame boundaries, concat file contents and safe `ffmpeg -n` concat/mux commands. Ensure cwd is the real root, new directory does not exist, and inputs don't change. Invoke only on explicit owner approval; reserve the directory exclusively, preserve logs, verify every chunk, master audio and exact video timing before concatenating/muxing. The plan does not verify live media or enforce permissions; owner and local director must inspect. Use the normal studio manifest/gates for the complete episode. `--clean` omits burned subtitles if needed; do not reuse chunks made with another mode.

## Roadmap to actual full episode support

1. Bind the manifest to the existing episode directory and reconcile prologue title and known approved files. Do not mark whole episode ready merely because prologue exists.
2. For each chapter, provide actual approved narration WAV and source-checked script; select a chapter-specific scene/timeline contract with unique output paths, not shared `timeline.py` mutation. Use `timeline.py` as a reference for fields (shots/overlaps, narration end, title/cue timing, intentional fades, asset refs, sound cues), not as data for another story.
3. Refactor in a separate branch or reviewed new renderer/adapter: explicit episode and chapter IDs, input timeline/asset manifest, source hash, invocation revision, output path, codec settings, frame boundaries. First prove a tiny sample for Chapter I. Validate actual script and word times and each chapter’s media. This kit does **not** implement that complete refactor without the missing media and project context.
4. Assemble the reviewed prologue and full chapters into a complete episode with actual chapter offsets and consistent media specs. Plan transitions and pacing; avoid blindly concatenating a 58.6 s prototype as Chapter I. Perform final comprehensive review before YouTube release.
5. Adapt chapter-based social edits only after verified YouTube release; use clean vertical outputs and CTA. Do not automatically upload or run ads. Maintain explicit approvals, source coverage and evidence ledger.
