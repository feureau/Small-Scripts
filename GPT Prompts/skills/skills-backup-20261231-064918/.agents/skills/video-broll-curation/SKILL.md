---
name: video-broll-curation
description: >-
  Curates chronological, section-pinned B-roll for V1/A1 + V2/A2 (100%
  checkerboard) and V6/A3 (partial or 40% cue-pinned inserts) using dense
  contact sheets and visual QA. Use when selecting or repairing B-roll plans.
---

# Video B-Roll Curation (Stage 3B)

Follow [BROLL_PIPELINE_USAGE.md](../../../EDLFCPX/BROLL_PIPELINE_USAGE.md) and [OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md](../../../EDLFCPX/OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md).

## Hard Rules (Zero Exceptions)
1. **No Auto-Fill / No Round-Robin:** Never cycle round-robin across episodes mid-thought and never step source timestamps mathematically without visually inspecting frames.
2. **Pre-Probe Every Source:** Inspect `dur_sec`, `src_fps`, resolution, and `audio_streams` (`ffprobe`) for every candidate file. Flag any multi-audio-stream file (`audio_streams > 1`) before assembly.
3. **Dense Visual Contact Sheets + `read_file` Inspection:**
   - Trailers / short clips (`<= 4 min`): **`1.0s–2.0s` step** (sparse 15s sheets miss exact 2-second shots).
   - Feature films / episodes: **`2.0s–3.5s` step** across target scene windows.
   - Inspect **every** sheet via `read_file`. Exclude black fades, studio logos, countdown clocks, end credits, and burned-in subtitles.
4. **Copyright Cap & Chronological Decisions JSON:**
   - Keep every clip strictly **`<= 3.4s`** (typical `2.8–3.3s`), with a 1-line `reason` tying the shot to its exact spoken narrative section.
   - When converting timeline `dur_frames` to source `src_out` (`23.976`/`24`/`30` -> `60p`), compute `src_span = math.ceil(dur_frames * float(src_fps) / tl_fps)` so `0` combined gaps occur.
5. **Track & Collision Strategy:**
   - **`100%` continuous coverage (`V1/A1` even + `V2/A2` odd):** Verify `0` combined gaps from frame `0` to `v5_end`.
   - **Partial / anchor inserts (`V6/A3`, e.g. `40%`):** Preserve existing verified `V6` clips unless explicitly asked to replace them; verify actual coverage `%` hits target; **avoid `V9` card windows** unless the `V6` shot directly illustrates that card's exact beat.
6. **Sequential QA Sheet:** Render and inspect a contact sheet of the placed clips in timeline order via `read_file` before assembling in Resolve.
