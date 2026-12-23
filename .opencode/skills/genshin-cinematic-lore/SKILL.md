---
name: genshin-cinematic-lore
description: Plan and assemble canon-aware hybrid cinematic Genshin Impact lore videos from approved scripts and Qwen3-TTS narration. Use for episode scene breakdowns, visual plans, asset lists, preview edits, subtitles, and Shorts adaptations.
---

# Genshin Cinematic Lore Skill

Use this skill when creating or revising a Genshin Impact lore episode, chapter, cinematic video, trailer-like sequence, or Shorts adaptation for this project.

## 1. Read project references first
Read:
- `AGENTS.md`
- `STYLE_BLUEPRINT.md`
- `references/canon-rules.md`
- The current episode script and any source notes.
- The supplied narration audio metadata, if available.

If a referenced file is missing, report it. Never claim to have checked unavailable source material.

## 2. Confirm the production inputs
Identify:
- Episode/chapter title.
- Approved script version.
- Narration file(s), sample rate, duration, and channel count.
- Available gameplay footage, screenshots, maps, images, music, and SFX.
- Target format: long-form 16:9 or Shorts 9:16.
- Desired preview duration and output location.

Do not regenerate narration by default. The approved Qwen3-TTS Narrator V3 WAV is the timing and performance source.

## 3. Build a narration-led scene breakdown
Split the narration into coherent visual beats. For each beat record:
- Scene ID and narration time range.
- Exact narration excerpt or opening/closing words.
- Narrative purpose and emotional beat.
- Primary visual and optional secondary visual.
- Camera/motion treatment.
- On-screen text, only if it adds value.
- Music/SFX cue.
- Asset source and canon confidence.
- Asset status: available, needs capture, needs creation, or blocked.

Keep the edit narration-led. Do not force a visual change every few seconds if a longer shot supports the mood.

## 4. Choose visuals using the hybrid hierarchy
Prefer authentic in-game footage/screenshots for named Genshin locations, characters, architecture, and recognizable objects. Use maps and motion graphics to explain geography or chronology. Use original atmospheric artwork for mood, transitions, and abstract concepts.

Never present generated artwork as official Genshin footage. Do not fabricate a character's appearance, costume, location, ritual, or action. If a visual is interpretive, label it as a reconstruction in the asset log.

## 5. Create an asset plan before editing
Produce `reports/asset-list.md` with:
- Asset ID
- Scene ID
- Description
- Source/provenance
- Rights/usage note if known
- Required aspect ratio/resolution
- Status
- Filename/path

Do not download, generate, or replace assets without a clear plan. Flag copyrighted music, uncertain licenses, watermarks, and low-resolution material.

## 6. Assemble a preview, not a final by default
Create a 30–60 second preview unless the user specifies otherwise. Use the real narration segment, representative visuals, temporary music/SFX, and subtitles if practical.

Before editing, inspect available tools and media. Use installed tools only when available. FFmpeg may be used for deterministic assembly; a GUI editor may be used for detailed finishing. Do not assume a particular editing application or plugin is installed.

Ask before:
- Replacing source files.
- Generating large batches of images/video.
- Installing software or dependencies.
- Using paid services or paid APIs.
- Publishing or uploading.

## 7. Audio, subtitles, and pacing
- Keep narration clear and intelligible.
- Preserve natural pauses.
- Avoid clipping and abrupt cuts.
- Duck music under speech.
- Use restrained ambience and purposeful SFX.
- Synchronize subtitles to spoken words; do not merely divide text into equal blocks.
- Use readable subtitle placement and safe margins.

## 8. Technical export defaults
Long-form:
- 1920x1080, 16:9
- 24 or 30 fps, matching source/edit decision
- H.264 MP4 preview; final codec can be chosen with the user
- AAC audio, preserving source quality as far as the render pipeline allows

Shorts:
- 1080x1920, 9:16
- Reframe deliberately; do not blindly crop the long-form master
- Keep key character/action within vertical safe areas

Always inspect the rendered preview for black frames, missing media, audio sync, clipping, subtitle overflow, and unintended aspect-ratio changes.

## 9. Semi-automatic approval gates
Use these gates:
1. Script and canon review — approved before visual production.
2. Scene breakdown and asset plan — present for review if substantial creative assumptions are needed.
3. Preview — user reviews before final rendering.
4. Final export — user approves before publishing.

You may make reversible draft files without approval, but never publish or perform irreversible actions.

## 10. Update the style blueprint
After the user approves a video, update `STYLE_BLUEPRINT.md` with only proven improvements:
- Effective shot durations and transitions.
- Preferred visual treatments.
- Subtitle style.
- Audio balance and sound palette.
- Successful workflow optimizations.

Do not treat unapproved experiments as permanent rules.

## Required deliverables
For each production request, create or update:
- `script/` — approved narration/script.
- `reports/scene-breakdown.md`
- `reports/asset-list.md`
- `edit/` — project/timeline or assembly script.
- `exports/preview.mp4` — preview when technically possible.
- `reports/production-report.md` — completed work, assumptions, blockers, and approval request.

If a preview cannot be rendered, provide the scene plan and explain exactly what input or tool is missing.
