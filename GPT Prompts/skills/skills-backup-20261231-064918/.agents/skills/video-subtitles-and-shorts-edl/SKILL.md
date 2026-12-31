---
name: video-subtitles-and-shorts-edl
description: >-
  Produces post-render English, Simplified Chinese (-zh), and Indonesian (-id)
  SRT subtitles and Resolve-compatible 3-minute / 60s Shorts chapter-marker
  EDLs matching vid.py presets. Use after rendering into 06_Renders.
---

# Subtitles & Shorts Marker EDLs (Stage 5A)

Read [SEO_Transcribe_Video.md](../../../SEO/SEO_Transcribe_Video.md), [srt_fix.md](../../../srt_fix.md), [SRT_Translate_ZH.md](../../../SRT_Translate_ZH.md), [EDL_Shorts_3min_Chapter_Markers.md](../../../SEO/EDL_Shorts_3min_Chapter_Markers.md), and [EDL_Shorts_Chapter_Markers.md](../../../SEO/EDL_Shorts_Chapter_Markers.md) before generating outputs.

## 1. Exact Preset-Matched Filenames (`vid.py`)
For `Vertical Hybrid Duo Seam Hardsub HD - Chapter Split - {HDR|SDR}`, use **hyphenated** stems (never spaces, never `.en.srt`, never `-cn.srt`):
- Videos: `1. <Project> {60p|24p} {HDR|SDR}-top.mkv` and `-vertbot.mkv`
- Subtitles: `<base>-en.srt` and `<base>-zh.srt` (or `<base>-id.srt` if requested)
- Shorts EDL: `<base>-shorts-3min.edl` (or `-shorts.edl`)

## 2. Subtitles (`-en` & `-zh`)
1. Run `seo_tools.py stale "<video_path>"` first if render timing is unverified.
2. Repair all proper-noun ASR spellings against `01_Docs/*.txt` **without** shifting aligned millisecond timestamps; verify with `speech_edit_engine check-captions`.
3. Author natural, witty sentence-grouped Simplified Chinese in `<base>-zh.srt` covering EN `1..N` with `0` drift.

## 3. Resolve Blue Marker Shorts EDL
1. Probe render FPS and exact duration (`ffprobe`). Use zero-based NDF timecodes starting at `00:00:00:00`.
2. Emit sequential 3-digit 1-frame point events with ` |C:ResolveColorBlue |M:Short NN: <Title> ... |D:1` (never plain `* SHORT` comment lines).
3. **Every chapter interval must satisfy `duration_frames / fps < 180.0`**, including the last content Short. Mark standalone sign-offs separately as `Outro: Closing Sign-Off`.
4. Validate read-only via [markerinjector.py](../../../../Programming/markerinjector.py):
   ```powershell
   & $PY -c "import sys; sys.path.insert(0, r'F:\GitHub\Small-Scripts\Programming'); import markerinjector; print(len(markerinjector.parse_edl(r'<edl_path>')))"
   ```
