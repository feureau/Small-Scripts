---
name: video-pipeline-audit
description: >-
  Runs a thorough read-only end-to-end audit across V5/A5 speech edits, V9
  motion graphics (including trigger-word timing drift and alpha integrity),
  V6/A3 B-roll (duration caps, collisions, linking), V7/V8 HDR adjustment
  clips, and DaVinci Resolve state. Use after assembly, after any V5 trim, or
  before rendering.
---

# Video Pipeline Audit (Post-Assembly / Post-Trim Gate)

Run this **read-only** audit after every Resolve assembly, after any `V5` trim or `V9`/`V6` adjustment, and before rendering into `06_Renders/`. **Never** claim a project is clean until every section below is verified directly against the current files and live Resolve timeline.

## 1. Environment
```powershell
$env:HF_HOME = "F:\Program Files\AI\hf_cache"
$env:HF_HUB_OFFLINE = "1"
$PY = if ($env:SPEECH_EDIT_PYTHON) { $env:SPEECH_EDIT_PYTHON } elseif (Test-Path "C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe") { "C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe" } else { "python" }
```

## 2. `V5/A5` Speech Edit Integrity (`gate-project`)
Run:
```powershell
& $PY -m speech_edit_engine gate-project --project-dir "<proj_dir>" --stage v5
```
Must return `"ok": true` with `0` failures. Inspect and explicitly report every warning:
- **`Immediate word stutters`** (e.g., `for for`, `he he`, `a a`) — cut via `decisions.json` unless intentionally rhetorical.
- **`Clipped words at event boundary`** (`clipped: true`) — verify trailing syllables aren't cut off.
- **`Tight event tail margins (<3f)`** — confirm `+5f` tail breathing room where no adjacent rejected take blocks it.
- **`Unapproved >=3w unscripted insertions`** — review the printed `±4`-word `context` string; never bulk-approve stumbles or off-camera directions.
- Confirm **`revision_fingerprint`** matches across `<Stem>_cutlist.json`, `edited_words.json`, and `edit_findings.json`.

## 3. `V9` Motion Graphics Audit
Inspect `04_Timelines/MG/<Stem>_v9_manifest.json` + exported `.mov` files:
- **`ffprobe` check on every `.mov`:** 1 video stream, `0` audio streams, exact `nb_frames == duration_frames`, matching resolution/fps, and **`pix_fmt` starts with `yuva`** for every `OVL` clip.
- **Bounds & overlaps:** `0` overlaps, `0` clips `< 0` or `> v5_end`.
- **Trigger-word drift check:** Compare each `V9` cue `rec_in` against its spoken trigger phrase in `03_Transcripts/edited_words.json`. **Any cue with `|delta| > 1.5s` must be re-anchored** (common after trimming stumbles out of `V5`).

## 4. `V6/A3` (and `V1/V2`) B-Roll Audit
Inspect `04_Timelines/B-Roll/*.json`:
- **Duration cap:** Every clip strictly `<= 3.4s` (`<= 204f` @ `60 fps`).
- **Bounds & overlaps:** `0` overlaps on the same track, `0` clips `> v5_end`.
- **`V9` `FULL` collision check:** `0` `V6` clips overlapping any `V9` `FULL` opaque plate window.
- **Audio:** Single native stream per file at `0.0 dB` (never `-96.0 dB`), `100%` linked.
- **Checkerboard (when used):** `0` combined `V1/V2` gaps from `0` to `v5_end`.

## 5. DaVinci Resolve Live Timeline Audit (`audit-resolve`)
Run:
```powershell
& $PY -m speech_edit_engine audit-resolve --project-name "<Project Folder Name>" --cutlist "<proj_dir>\03_Transcripts\<Stem>_cutlist.json" --manifest "<proj_dir>\04_Timelines\MG\<MG>.json"
```
Confirm:
- Template is **`1. Assembly {60p|24p} HDR.drt`** (unless user explicitly requested SDR).
- `ok: true`, `v5_gaps: []`, `v5_a5_sync_mismatches: []`, `a5_mono_target_channel_ok: true`, `obs_fanout_tracks: {}`, `trailing_track_overhangs: []`.
- `av_link_report`: `100%` of `V5/A5`, `V6/A3` (and `V1/A1`, `V2/A2` if used) linked.
- `gfx_report`: `placed_count == manifest_count`, `overlaps: []`, `mismatches: []`, `bad_alpha: []`, `past_v5_end: []`.
- **Report any `adjustment_clip_underhangs`** (`V7`/`V8` ending before `v5_end`) explicitly so the user knows to drag their right edges in Resolve.
- `TargetDir` points to `<proj_dir>/06_Renders`.

## 6. Report Format
Always summarize with exact pass/warn/fail counts per section (`V5/A5`, `V9`, `V6/A3`, Resolve live state), listing every remaining warning or manual step verbatim — never claim "zero issues" if any warning, stutter, clamped tail, or underhang remains.
