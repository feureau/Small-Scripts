---
name: video-essay-pipeline
description: >-
  Orchestrates end-to-end video essay production from raw OBS camera recordings
  through speech editing, motion graphics, B-roll curation, DaVinci Resolve
  assembly, subtitles, Shorts EDLs, SEO packaging, and thumbnails. Use when
  initializing or processing a video essay project folder (e.g. YYYY-MM-DD - Topic).
---

# Video Essay Pipeline Router

Use this skill as the top-level coordinator for numbered video essay projects (`01_Docs` through `07_SEO`). **Never improvise stages from memory** — activate and follow the dedicated stage skill at each boundary.

## Canonical Folder Setup (Non-Destructive)

Organize flat project roots into:
- `01_Docs/` — essay scripts (`*.txt`), cue lists (`*.md`)
- `02_Footage/Camera/` — active timestamped `*-Rec.mkv` recordings
- `02_Footage/Archive/` — quarantine `*_Replay.mkv` and any `0`-byte `.srt` + `.mkv` pairs
- `02_Footage/B-Roll/` and `02_Footage/Images/` — local stills, comic panels, portraits
- `03_Transcripts/` — matching `*-Rec.srt` sidecars, manifests, and `edited_words.json`
- `04_Timelines/{Assembly,B-Roll,MG,Markers}/`
- `05_GFX_Audio/{Track6_48k,motion_graphics}/`
- `06_Renders/` — final `.mkv`, `.srt`, `.edl`, and render-sidecar SEO files
- `07_SEO/Thumbnails/` — packaging briefs and thumbnails (when used)
- `scratch/` — temporary contact sheets and helper scripts (never pollute root)

## Stage Sequence & Skill Handoffs

1. **Stage 0–2 (Speech Edit & `V5` Lock):** Load [video-speech-edit](../video-speech-edit/SKILL.md). Do **not** begin `V9` or B-roll until `gate-project --stage v5` returns `"ok": true`.
2. **Stage 3A (`V9` Motion Graphics):** Load [video-motion-graphics](../video-motion-graphics/SKILL.md).
3. **Stage 3B (`V1/V2` & `V6/A3` B-Roll):** Load [video-broll-curation](../video-broll-curation/SKILL.md).
4. **Stage 4 (Resolve DRT Assembly):** Load [davinci-resolve-assembly](../davinci-resolve-assembly/SKILL.md).
5. **Stage 4B (Post-Assembly / Post-Trim Full Audit):** Load [video-pipeline-audit](../video-pipeline-audit/SKILL.md) — required after assembly, after any `V5` trim or `V9`/`V6` shift, and before rendering.
6. **Stage 5A (Subtitles & Shorts EDL):** Load [video-subtitles-and-shorts-edl](../../SEO/video-subtitles-and-shorts-edl/SKILL.md).
7. **Stage 5B (SEO Packaging):** Load [video-seo-packaging](../../SEO/video-seo-packaging/SKILL.md).
8. **Optional Thumbnails:** Load [thumbnail-pipeline](../../Thumbnail/thumbnail-pipeline/SKILL.md).

Reference: [PIPELINE.md](../../../EDLFCPX/PIPELINE.md)
