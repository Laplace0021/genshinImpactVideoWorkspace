# Manifest format (schema_version 1)

All paths are relative to the workspace root, not to the manifest file. Paths cannot escape the workspace; output directories are new, no symlink components. IDs: `s01-a01-e01` and `p01`; scene/asset/run IDs are short letters, digits, `_` or `-`. Use source evidence IDs in scene claim lists. JSON template values are illustrative, not actual file names/sources/durations; replace before validation. `plan` checks and fingerprints inputs without creating output. `render` requires explicit `--execute` and an exact owner receipt or eligible owner-authored standing chapter preview grant (see PREVIEW_GRANTS.md). `sample-plan`/`sample` create a sample-specific fingerprint scoped to selected scene and count.

## Common
| Field | Meaning |
|---|---|
| schema_version | 1 |
| kind | chapter, episode, vertical |
| episode_id / chapter_id | Studio episode and (for chapter/vertical) part IDs |
| title / revision | human title and version integer |
| canon_cutoff | exact current Studio config cutoff for chapter/episode final (7.1 currently) |
| video | even width/height in 16:9 or 9:16, fps 12–60 integer, x264 preset, CRF 12–30 |

## Chapter
- `duration_frames` authoritative integer picture length; start/end boundaries in frames (end exclusive); `tail_frames` intentional extra picture after narration. `narration`: `asset_id` of approved WAV, `start_frame` default 0, `gain_db` default 0; measured WAV and total must align to within one frame, narration never cut intentionally. For private drafts only use explicitly approved sample WAV, do not regenerate the existing narration.
- `editorial_review`: `script_reference`, `timeline_reference`, `asset_reference` (actual owner review references, no automatic approval); source reviews and claim/production artifacts are also pulled from shared Studio manifest.
- `assets`: IDs -> `{path, kind: image|video|audio|font, source, rights_status: approved|review_needed|placeholder, reconstruction?, expected_sha256?}`. Source/provenance not a claim of license; final requires approved. Hash every referenced/declared input; no file mutations. Image assets PNG/JPEG/WebP/BMP/TIFF; audio WAV/other ffprobe-readable source, narration WAV required; video files ffprobe-readable.
- `scenes`: ordered list `{id, kind, start_frame, end_frame, asset_id?, claim_ids?, ...}`. First start 0; final end total; no gaps; adjacent overlaps dissolve; no triple overlap or fully nested shots. Image uses `motion` with normalized `x_start/x_end/y_start/y_end` center, zoom_start/zoom_end 1–3. Video has `source_start_seconds` and sufficient real media; source video audio is intentionally not used (narration-led mix). Card has `text`, optional `background` #RRGGBB, `font_asset` (otherwise system/default), no invented canon. `grade` optional `{brightness:-0.5..0.5, contrast:0.5..1.5, saturation:0..2}`. `fade_in_frames`/`fade_out_frames` optional, total <= scene length. `overlays` optional image items `{asset_id, x, y, width, opacity, start_frame, end_frame}` normalized top-left/width, abs frame ranges inside scene, including preserved RGBA alpha; reject overlays outside frame. Overlay is static with timing; use video scenes for complex animation.
- `audio_tracks`: optional up to 12 audio asset entries `{asset_id,start_frame,end_frame,gain_db,loop}`; explicit duration, below narration unless reviewed. Nonlooping sources must cover range. Narration resample/derivative only, original checksum protected.
- `captions`: ordered nonoverlapping absolute frame cues `{start_frame,end_frame,text}` max 180 chars and 2 lines. Use real word timings and manual review. `burn_captions` optional bool, produces separate captioned derivative if true and ffmpeg subtitles filter available. Clean master always separate.

## Episode assembly
- `parts`: in exact order matching every `studio/episodes/<episode_id>.json` chapter. Each `{chapter_id, title?, path, owner_review_reference, expected_sha256?, caption_path?}`; p00 from first episode requires exact SHA. Need real reviewed video with audio; no accidental partial full-episode claim. Probe duration; normalize image fit/pad, video frame rate, audio duration/sample rate/channel layout; output chapter offset table plus SRT if supplied, flag partial caption coverage.

## Vertical
- `source_path`, optional `expected_sha256`, real `owner_review_reference`, `source_kind: episode_master|chapter_master`; full episode source requires `assembly_report_path` (source hash and chapter bounds checked against report). `start_seconds` source-relative, `duration_frames` integer <=600s at output fps; must remain within source duration/selected chapter. `framing: fit|crop`; crop `focus_x/focus_y` 0..1. `captions` optional clip-relative frame cues max 120 chars/two lines, `burn_captions`. Studio manifest must have verified YouTube URL record and current publish_youtube gate; no actual network check/upload.

## Approval receipt
`approved:true`, `fingerprint` exactly returned by current plan, `kind` matching manifest kind, `scope: preview|final|promotion`, `owner_reference` and `recorded_at` actual. It is a bookkeeping guard, not proof of human consent or rights; agents cannot grant approval. Samples need preview scope; whole episode final; vertical promotion. Every successful render reports `rendered_needs_review` until human QC. All outputs and logs are fresh and protected; input hashes checked again before/after execution. No mutation of existing prologue/legacy sources.
