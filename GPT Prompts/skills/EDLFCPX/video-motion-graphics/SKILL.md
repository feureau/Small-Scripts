---
name: video-motion-graphics
description: >-
  Designs, times, renders, and visually verifies V9 motion graphics and framed
  archival/comic cards for video essays (Path A Remocn or Path B 60fps ProRes
  4444 OVL / 422 HQ FULL). Use when authoring, timing, or reviewing V9 overlays.
---

# Video Motion Graphics (`V9`, Stage 3A)

Follow [OTIO_Remotion_Motion_Graphics_Pipeline.md](../../../EDLFCPX/OTIO_Remotion_Motion_Graphics_Pipeline.md) and [OTIO_Image_Sourcing_and_Insertion.md](../../../EDLFCPX/OTIO_Image_Sourcing_and_Insertion.md).

## 1. Choose Renderer Path
- **Path A (`remocn-studio-template`):** Stat-heavy, gaming, or hero-portrait overlays (`concurrency: isOvl ? 4 : 8`, 60 fps ProRes).
- **Path B (Python/PIL + FFmpeg `prores_ks`):** Editorial/essay typography cards (`#121319` dark field + `#F4F0E8` warm white + `#D89A3C` antique amber; `#F2ECE0` pale paper + `#16161A` dark ink for comic/archival cards; `4444` `yuva444p10le` `OVL` / `422 HQ` `FULL`).

## 2. Hard Timing & Quality Rules
1. **100% LLM Trigger-Word Timing:** Anchor `in_sec` directly to the exact spoken trigger phrase in `03_Transcripts/edited_words.json` or `*_edited_timeline.srt` (accounting for ASR proper-noun typos). **Never** stretch cards across whole SRT cues or paragraph bounds.
2. **Reading-Load Durations:**
   - Short punch/term: `2.5–3.5s`
   - Standard editorial card / anagram: `4.5–6.0s`
   - Dense multi-row timeline card: `6.5–7.5s`
   - **Hard caps:** `0` clips `> 8.0s`, `0` overlaps.
3. **Density & Gap Appraisal:** Target ~1 informative card every `30–55s` where visuals clarify names, dates, quotes, or comparisons. Run `inspect-gfx-gaps` and record `llm_gap_appraisal` in `edit_findings.json` when using `cues_manifest.json`.
4. **Zero Bad Glyphs or Placeholder Copy:** Draw checkmarks and motifs as **vector shapes** (never rely on Segoe UI Unicode glyph coverage). Never leave baked prompt text (e.g., `"Use the same verbal triggers."`).
5. **Licensed Comic / Archival Panels:** When a licensed archive or user image folder exists (e.g., `02_Footage/Images/` or `E:\Movies\...\Secret Wars\`), extract and visually inspect page contact sheets first before framing panels onto pale-paper cards.

## 3. Mandatory Visual Contact Sheet QA & Export Rules
Before placing in Resolve, render a labeled contact sheet of **all** generated cards over dark charcoal (`#16161C`) and inspect via `read_file`:
- Verify text clears borders and right-side motifs (widen card if any line comes close).
- Verify no portrait face overlap, clipping, or broken fades.
- **Offline Remocn Fonts:** Replace remote `@remotion/google-fonts` fetches with bundled local fonts in `public/fonts/` so headless Chromium renders 100% offline.
- **ProRes 4444 Alpha Export:** Export transparent `OVL` clips via `remotion render` CLI (`--codec=prores --prores-profile=4444 --pixel-format=yuva444p10le --image-format=png`), **never** rely on `renderMedia()` alone without verifying `ffprobe` reports `pix_fmt=yuva*`, exact `nb_frames`, and `0` audio streams.
- **Archival Identity QA:** Visually inspect Wikimedia/Wikipedia contact sheets before wiring into Remocn scenes to catch modern photos, misidentified portraits, or rate-limit misses.
- Output `04_Timelines/MG/<Stem>_v9_manifest.json` ready for `speech_edit_engine place-gfx` or `assemble-resolve --gfx-manifest`.
