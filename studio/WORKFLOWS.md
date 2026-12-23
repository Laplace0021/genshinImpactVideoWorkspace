# Studio workflows and handoffs

## Weekly episode production (target, not an automatic deadline)
Day 1: research and source/connection audit; Day 2: beat sheet and approved narration; Days 3–4: Qwen3-TTS WAV ingestion, visuals, asset rights, edit plan; Day 5: preview and revisions; Day 6: approved final render, QC and YouTube publication by owner; only after live URL is verified: vertical chapters for TikTok/Reels and promotion, Day 7 review/buffer. Research for following episode may overlap. Saturday is proposed, no exact upload time fixed. Maintain at least one ready episode of buffer where feasible. Benchmark actual workload before promising weekly output.

## Workflow gates
| Gate | ChatGPT | OpenCode | Owner evidence |
|---|---|---|---|
| Research | framework, evidence & controversy | inventory sources, graph/claim ledger, audit cutoff | reviewed source and claim set |
| Script | narrative & chapters, pronunciations | store clean narration, production plan, map source IDs | approved script revision |
| Assets | storyboard & visual direction | inspect approved WAVs, order & durations, sources/rights and exact scene plan | approved asset manifest |
| Preview | review narrative and visuals | build reversible small draft from existing pipeline; no final render | approved preview |
| Render | confirm scope | benchmark, run approved command, keep logs/output separately | explicit final-render authorization |
| QC | narrative accuracy | ffprobe, playback, timing, subtitles, rights and completeness | reviewed final export |
| YouTube | title, thumbnail, description/chapters | prepare release package only | owner publishes/authorizes; record truthful URL/time |
| Social | hooks, CTA, cut list | reframe clean vertical master and create localized caption files | YouTube verified live + separate social approval |
| Review | evaluate results | import analytics export | owner approves changes |

## Handoff packet
Manual exchange, not synced automatically. Local: use `python studio/tools/studio.py handoff s01-a01-e01`. It creates a new JSON under studio/handoffs/ and never uploads. Share it plus necessary approved file excerpts with ChatGPT (do not include passwords, keys, raw copyrighted corpus or private tokens). ChatGPT produces a draft containing revision, episode ID, proposed changes, evidence IDs and target files. Save it under studio/handoffs/incoming/ with a new filename; review it before applying. OpenCode compares revision and source state. If stale, reconcile with owner; no blind overwrite. Director commits accepted changes and bumps manifest revision. Changes to facts/scripts/audio/edit plan invalidate dependent approvals; reconcile graph updates and decision ledger. Reinspect inputs; run status/check and attach reports.

## Local media specifics
Use actual episode-folder binding, not guessed paths. The inherited starter suggested source/script/audio/visuals/music/subtitles/edit/exports/reports. Existing project may differ. Keep input WAV exact; render/edit only derived assets. `inspect-audio` reads WAV headers and SHA-256; manifest order is authoritative; it does not transcribe, assess pronunciation, loudness or sync. If format unsupported, inspect with ffprobe after owner authorization. Subtitle alignment uses clean script and verified transcript/timecodes; no invented timing. Validate final codec, resolution, fps, duration, no missing audio, clipping, black gaps/cutoff, legible subtitles and actual playback. Use actual ffprobe and review rather than assuming export is correct. No render in this kit: integrate existing render_video.py only after inspecting actual flags and timing. Benchmark small plain/complex samples with one simple command each; choose workers based on actual throughput and memory.

## Failure handling
Missing corpus/authority => draft planning allowed, release-grade lore claims blocked. Quota/GPU exhausted => use supplied WAV; no paid purchases or service switching. Unknown tool or shell parser refusal => supported tool/command shape, do not bypass. Bad WAV => stop and report file, issue, requested owner action. Render failure => preserve logs and inputs; do not kill unrelated work. Incomplete asset rights => replace/obtain approval before publication. Deadline slips => simplify scope or reschedule with owner; do not lower canon/quality standards.
