---
name: davinci-resolve-assembly
description: >-
  Assembles, updates, and audits DaVinci Resolve Studio timelines from locked
  cutlists, OTIO files, B-roll manifests, and V9 graphics using studio HDR/SDR
  .drt templates and speech_edit_engine. Use whenever touching DaVinci Resolve.
---

# DaVinci Resolve Assembly & Audit (Stage 4)

Follow [OTIO_Resolve_Interoperability.md](../../../EDLFCPX/OTIO_Resolve_Interoperability.md), [OTIO_Frame_Rate_Contract.md](../../../EDLFCPX/OTIO_Frame_Rate_Contract.md), and [DVR_Dual_Format_Horizontal_Vertical.md](../../../DaVinci%20Resolve/DVR_Dual_Format_Horizontal_Vertical.md).

## 1. Engine-First Rule (No Ad-Hoc Scratch Assembly Scripts)
Never write custom `scratch\assemble_*.py` scripts that re-implement timeline import/mapping. Use `speech_edit_engine`:
```powershell
$PY = if ($env:SPEECH_EDIT_PYTHON) { $env:SPEECH_EDIT_PYTHON } elseif (Test-Path "C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe") { "C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe" } else { "python" }

# Direct assembly (V5/A5 + optional V1/V2 checkerboard + V6/A3 + V9):
& $PY -m speech_edit_engine assemble-resolve --project-dir . --cutlist 03_Transcripts\<Stem>_cutlist.json [--checkerboard-plan 04_Timelines\B-Roll\<CB>.json] [--broll-plan 04_Timelines\B-Roll\<V6>.json] [--gfx-manifest 04_Timelines\MG\<MG>.json]

# Or from verified master OTIO:
& $PY -m speech_edit_engine assemble-from-otio --project-dir . --otio 04_Timelines\Assembly\<Stem>_Master.otio

# Standalone V9 refresh:
& $PY -m speech_edit_engine place-gfx --project-name "<Project Folder Name>" --manifest 04_Timelines\MG\<MG>.json
```

## 2. Non-Negotiable Timeline Invariants
- **Studio DRT Template (HDR Always Default):** Never call `CreateEmptyTimeline()`. Always import `../../../DaVinci Resolve/1. Assembly {60p|24p} HDR.drt` by default — **even when raw OBS camera recordings are tagged `bt709` / `yuv420p`**. Only pass `--sdr` / use `SDR.drt` when the user explicitly requests SDR. Rename `"Assembly"` -> `<Project Folder Name>` (`-top` / `-vertbot` / `-bot` suffixes supported).
- **Presenter Audio (`A5`):** Map OBS camera `MediaPoolItem`s to **Mono Track 6 `ch [11]` on `A5` only**. `A6–A10` must contain **`0`** clips.
- **B-Roll Audio:** Map every B-roll `MediaPoolItem` to a single native `Mono`/`Stereo`/`5.1` stream (`linked_audio: {}`) at **`0.0 dB`** (never `-96.0 dB`). Link **`100%`** of `V1/A1`, `V2/A2`, `V5/A5`, and `V6/A3` pairs.
- **Graphics & HDR Adjustment Clips:** Set `Alpha mode = Straight` on all `V9` `OVL` clips. Verify `V7`/`V8` HDR adjustment clips span `0 → v5_end` (if Resolve API blocks `SetEndFrame` on an existing adjustment clip, explicitly tell the user to drag `V7`/`V8` right edges to `v5_end`).
- **Render Folder & Save:** Set `TargetDir = <project_dir>/06_Renders`, park playhead at `00:00:00:00`, and `SaveProject()`.

## 3. Mandatory Read-Only Verification
Run **all** of these checks after every Resolve assembly **and** after any later V5 trim or V9/V6 change (must report `ok: true`, `a5_mono_target_channel_ok: true`, `obs_fanout_tracks: {}`, `checkerboard_gaps: []`, `0` `V9` overlaps/mismatches/overhangs, and `0` `V9` `FULL` vs `V6` collisions):
```powershell
& $PY -m speech_edit_engine audit-resolve --project-name "<Project Folder Name>" --cutlist 03_Transcripts\<Stem>_cutlist.json --manifest 04_Timelines\MG\<MG>.json
```
Also verify **every `V9` cue `rec_in` against its spoken trigger word in `03_Transcripts/edited_words.json`** (`|delta| <= 1.5s`) and run `gate-project --project-dir . --stage v5` if `V5` was modified. After rendering into `06_Renders/`, run:
```powershell
& $PY -m speech_edit_engine gate-project --project-dir . --stage full
```
