# Canonical Video Editing & Motion Graphics Pipeline

> **Skill-First Execution Mandate:** Before running any stage below, activate its governing skill (in skill-aware harnesses such as Antigravity, Claude Code, Codex, Cursor, or Gemini CLI) or `read_file` the linked `../skills/<Domain>/<skill>/SKILL.md` directly from disk. **Never** improvise CLI flags, track layouts, or QA gates from memory, and **never** import external LLM APIs (`google-genai`, OpenAI) — all LLM review gates run inside the active agent session and record findings in `03_Transcripts/edit_findings.json`.

## Modular Skills Index

Activate or `read_file` the governing `SKILL.md` under `../skills/` for each stage:
- **Router:** [video-essay-pipeline](../skills/EDLFCPX/video-essay-pipeline/SKILL.md)
- **Stage 0–2 (`V5` Speech Edit & Lock):** [video-speech-edit](../skills/EDLFCPX/video-speech-edit/SKILL.md)
- **Stage 3A (`V9` Motion Graphics):** [video-motion-graphics](../skills/EDLFCPX/video-motion-graphics/SKILL.md)
- **Stage 3B (`V1/V2` & `V6/A3` B-Roll):** [video-broll-curation](../skills/EDLFCPX/video-broll-curation/SKILL.md)
- **Stage 4 (Resolve DRT Assembly & Audit):** [davinci-resolve-assembly](../skills/EDLFCPX/davinci-resolve-assembly/SKILL.md)
- **Stage 5A (Subtitles & Shorts EDL):** [video-subtitles-and-shorts-edl](../skills/SEO/video-subtitles-and-shorts-edl/SKILL.md)
- **Stage 5B (Multi-Platform SEO):** [video-seo-packaging](../skills/SEO/video-seo-packaging/SKILL.md)
- **Thumbnails:** [thumbnail-pipeline](../skills/Thumbnail/thumbnail-pipeline/SKILL.md)
- **Script & Cue List:** [commentary-monologue-developer](../skills/Monologue/commentary-monologue-developer/SKILL.md)

## Domain Contracts Index

- **Environment & Paths:** [ENVIRONMENT_AND_ENGINE.md](ENVIRONMENT_AND_ENGINE.md) (System Python 3.13, `HF_HOME=F:\Program Files\AI\hf_cache`, `HF_HUB_OFFLINE=1`, `speech_edit_engine`)
- **Mixed-Rate Timing:** [OTIO_Frame_Rate_Contract.md](OTIO_Frame_Rate_Contract.md)
- **Speech Editing & Verification:** [OTIO_Shared_Speech_Editing_Engine.md](OTIO_Shared_Speech_Editing_Engine.md)
- **Motion Graphics (Remotion/Remocn):** [OTIO_Remotion_Motion_Graphics_Pipeline.md](OTIO_Remotion_Motion_Graphics_Pipeline.md) & [remocn-studio-template](../../../Motion%20Graphics%20Library/remocn-studio-template/README.md)
- **B-Roll & Image Sourcing:** [BROLL_PIPELINE_USAGE.md](BROLL_PIPELINE_USAGE.md), [OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md](OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md), [OTIO_Image_Sourcing_and_Insertion.md](OTIO_Image_Sourcing_and_Insertion.md)
- **Resolve Interchange:** [OTIO_Resolve_Interoperability.md](OTIO_Resolve_Interoperability.md)

---

## Skill-First Stage Router & Hard Gates

### Intake & Folder Hygiene
- **Governing Skill:** [video-essay-pipeline](../skills/EDLFCPX/video-essay-pipeline/SKILL.md)
- **Inputs:** Raw project folder (`*.txt`/`*.md` docs, `*-Rec.mkv`, `*-Rec.srt`, local B-roll/stills).
- **Outputs:** Non-destructive numbered layout (`01_Docs` through `07_SEO/Thumbnails`, plus `scratch/`), quarantining `*_Replay.mkv` and any `0`-byte `.srt` + `.mkv` pairs into `02_Footage/Archive/`.

### Stages 0–2 — Speech Edit & Mandatory `V5` Lock Gate
- **Governing Skill:** [video-speech-edit](../skills/EDLFCPX/video-speech-edit/SKILL.md) *(owns all `speech_edit_engine` CLI flags and schemas)*
- **Inputs:** `02_Footage/Camera/*-Rec.mkv`, `03_Transcripts/*-Rec.srt`, `01_Docs/*.txt`.
- **Outputs:** `probe_manifest.json`, `extract_manifest.json` (`05_GFX_Audio/Track6_48k`), `speech_evidence.json` (offline Parakeet TDT v3 default), `take_candidates.json`, `decisions.json`, `<Stem>_cutlist.json`, `edited_words.json`, `<Stem>_edited_timeline.srt`, `edit_findings.json`.
- **Hard Exit Gate:** Dual-horizon repeat check, script-diff check (every `>=3w` insertion & `>=4w` drop reviewed), chronological LLM readthrough recorded in `03_Transcripts/edit_findings.json`, and `speech_edit_engine gate-project --project-dir . --stage v5` returning `"ok": true` before any `V9` or B-roll work begins.

### Stage 3A — `V9` Motion Graphics & Framed Archival/Comic Cards
- **Governing Skill:** [video-motion-graphics](../skills/EDLFCPX/video-motion-graphics/SKILL.md)
- **Inputs:** Locked `03_Transcripts/edited_words.json` / `<Stem>_edited_timeline.srt`, `01_Docs/*Cue-List*.md` (if present), licensed/local stills or comic archives (`02_Footage/Images/`).
- **Outputs:** Path A (`remocn-studio-template`) or Path B (60 fps ProRes `4444` `OVL` / `422 HQ` `FULL`) renders + `04_Timelines/MG/<Stem>_v9_manifest.json` (or `05_GFX_Audio/motion_graphics/cues_manifest.json`).
- **Hard Exit Gate:** 100% LLM trigger-word timing (`0` clips `> 8.0s`, `0` overlaps), vector icons/motifs (no missing font glyphs or baked placeholder prompt copy), presentation-driven gap appraisal (`inspect-gfx-gaps` / `llm_gap_appraisal` when using `cues_manifest.json`), and full labeled contact sheet visually inspected via `read_file`.

### Stage 3B — LLM-Curated Chronological B-Roll (`V1/V2` & `V6/A3`)
- **Governing Skill:** [video-broll-curation](../skills/EDLFCPX/video-broll-curation/SKILL.md)
- **Inputs:** Locked `03_Transcripts/edited_words.json` / `<Stem>_cutlist.json`, local B-roll library, Stage 3A `V9` intervals.
- **Outputs:** Pre-probed source manifest (flagging `audio_streams > 1`), dense scene contact sheets (`1.0–2.0s` for trailers/clips `<= 4m`; `2.0–3.5s` for films/episodes), chronological decisions JSON + B-roll plan (`V1/A1` + `V2/A2` alternating checkerboard for `100%` gapless coverage; `V6/A3` for partial / `~40%` inserts preserving existing verified `V6` clips unless replacement is requested and avoiding blind `V9` collisions).
- **Hard Exit Gate:** Every clip `<= 3.4s`, `0` auto-fill/round-robin cycling, native B-roll audio preserved at `0.0 dB`, and sequential placed-clip timeline QA contact sheet inspected via `read_file`.

### Stage 4 — DaVinci Resolve `.drt` Assembly & Read-Only Audit
- **Governing Skills:** [davinci-resolve-assembly](../skills/EDLFCPX/davinci-resolve-assembly/SKILL.md) · [video-pipeline-audit](../skills/EDLFCPX/video-pipeline-audit/SKILL.md)
- **Inputs:** Studio template `F:\GitHub\Small-Scripts\DaVinci Resolve\1. Assembly {60p|24p} HDR.drt` (always default to **HDR** even when raw OBS camera recordings are tagged `bt709` / `yuv420p`; use `SDR.drt` / `--sdr` only when explicitly requested), locked cutlist / master OTIO, B-roll plans, `V9` manifest.
- **Outputs:** Live Resolve timeline `1. <Project Folder Name> {60p|24p} HDR` (plus `-top` / `-vertbot` / `-bot` deliverables), `TargetDir = <proj_dir>/06_Renders`, playhead at `00:00:00:00`.
- **Hard Exit Gate:** Engine-only assembly (`speech_edit_engine assemble-resolve` / `assemble-from-otio` / `place-gfx` — never ad-hoc scratch scripts), `A5` mapped to Mono Track 6 `ch [11]` with `A6–A10 = 0` clips, `100%` A/V clip linking, `Straight` alpha on `OVL`, `V7`/`V8` HDR adjustment clips spanning `0 -> v5_end`, and full `video-pipeline-audit` pass (`gate-project --stage v5`, `V9` trigger-word drift `<= 1.5s`, `V6` `<= 3.4s` & `0` `V9 FULL` collisions, `audit-resolve` returning `"ok": true`, and post-render `gate-project --project-dir . --stage full`).

### Stage 5A — Post-Render Subtitles & 3-Min Shorts Blue Marker EDL
- **Governing Skill:** [video-subtitles-and-shorts-edl](../skills/SEO/video-subtitles-and-shorts-edl/SKILL.md)
- **Outputs:** Exact hyphenated `vid.py` preset stems beside `1. <Project> {60p|24p} {HDR|SDR}-top.mkv` (paired with `-vertbot.mkv`): `<base>-en.srt`, `<base>-zh.srt` (and `<base>-id.srt` when requested), plus `<base>-shorts-3min.edl` (`|C:ResolveColorBlue |M:Short NN: ... |D:1`, zero-based `00:00:00:00`, every segment `< 180.0s`, verified via `markerinjector.parse_edl()`).

### Stage 5B — Multi-Platform SEO & Chapter-Split Shorts Sidecars
- **Governing Skill:** [video-seo-packaging](../skills/SEO/video-seo-packaging/SKILL.md)
- **Outputs:** Root video sidecars saved directly in `06_Renders/` beside `<base>.mkv` (`-youtube.txt`, `-youtube.json` with 4-key schema & `^[A-Za-z0-9 ]{1,30}$` tags, `-youtube-packaging.md`, `-bilibili.txt`, `-bsky.txt` `<= 300` chars, `-instagram.txt`, `-patreon.txt`, `-tiktok.txt`, `-tumblr.txt` with `0` `"YouTube"` mentions in non-YT copy), plus `HDR/en` Shorts `-youtube.json` and `SDR/en` `tiktok/` + `instagram/` captions (`\\?\` extended paths, skipping `*_Outro_*` and full-length renders).

### Optional Pre-Production & Thumbnails
- **Script Drafting, Teleprompter Formatting & Cue List:** [commentary-monologue-developer](../skills/Monologue/commentary-monologue-developer/SKILL.md)
- **Thumbnails & Clean Portrait Cutouts (`07_SEO/Thumbnails/`):** [thumbnail-pipeline](../skills/Thumbnail/thumbnail-pipeline/SKILL.md)
