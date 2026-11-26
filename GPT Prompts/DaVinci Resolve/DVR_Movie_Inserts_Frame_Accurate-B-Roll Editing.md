Populate my DaVinci Resolve project/timeline with frame-accurate checkerboard B-roll (`V1`/`V2` ↔ `A1`/`A2`) from `03_Transcripts/<stem>_broll_plan.json` (or `@[path/to/spotting_sheet.md]`) via the DaVinci Resolve MCP (`run_script`, or official `DaVinciResolveScript` module if MCP is disconnected while Resolve is open):

1. **Template Timeline & Safety Backup (NEVER `CreateEmptyTimeline`)**:
   - If populating an existing assembled timeline, duplicate it first to `<Timeline Name> - Backup (Pre-B-Roll)` and switch back to the main timeline.
   - If setting up a new project/timeline, organize Media Pool bins (`02_Footage/Camera`, `02_Footage/B-Roll`, `04_Timelines`), **import `f:\GitHub\Small-Scripts\DaVinci Resolve\1. Assembly 24p HDR.drt`** into `04_Timelines` via `mp.ImportTimelineFromFile(...)` (`start=0`, `12` video tracks, `13` Fairlight audio tracks), call `project.SetCurrentTimeline(tl)`, immediately rename it by replacing `"Assembly"` with the project name (`tl.SetName(tl.GetName().replace("Assembly", project.GetName()))`), and set/verify Deliver `TargetDir` to `<proj_dir>\06_Renders` *after* activating the timeline.

2. **Batched Media Import & Dynamic Multi-Stream `SetAudioMapping` (Zero Commentary Spill)**:
   - Import missing B-roll files into `02_Footage/B-Roll` in batches of `<= 5–6` files per call; match existing Media Pool clips strictly by `Type == "Video + Audio"`.
   - **NEVER hardcode `"embedded_audio_channels": 6`** (Blu-ray/movie `.mp4`/`.mkv` files often embed `12`, `18`, or `24` channels across commentary/foreign-dub streams). On **every** B-roll `MediaPoolItem`, dynamically read `emb = json.loads(mpi.GetAudioMapping())["embedded_audio_channels"]` and map **only track `"1"`** (`[1,2,3,4,5,6]` `"5.1"`, `[1,2]` `"Stereo"`, or `[1]` `"Mono"`), asserting `SetAudioMapping(...) == True` **before** appending so commentary/dub streams never spill onto `A3–A8`.
   - If also placing Camera A-roll (`cutlist.json`), map the 36-ch OBS `.mkv` to `"1": [25]` `"Mono"` (`A5` `Vocal 1`) + `"2": [31]` `"Mono"` (`A6` `Vocal 2` when `0:a:5` `> -50.0 dB`) so zero spill hits `A7–A10`.

3. **Preserve A-Roll / Grading Tracks & Disable `V5` Camera Video**:
   - On an already-assembled timeline, clear **only** `V1`/`V2` and `A1`/`A2` (`tl.DeleteClips(items, False)`), leaving `V5`/`A5`/`A6` (monologue A-roll), `V8` look/adjustment clips, and `Blue` chapter markers untouched.
   - Ensure **`V5` is disabled (`tl.SetTrackEnable("video", 5, False)`)** whenever Camera A-roll sits on `V5` so `V1`/`V2` B-roll displays cleanly underneath `V8`.

4. **Batched Checkerboard Append (`V1/A1` & `V2/A2`, `100%` Speed) & Explicit Linking**:
   - Append B-roll cues in batches of `<= 36–45` cues (`<= 72–90` video+audio items per call) alternating Odd cues (`1, 3, 5...`) on `V1`/`A1` and Even cues (`2, 4, 6...`) on `V2`/`A2` with `1:1` frame durations (`(endFrame - startFrame) == (rec_out - rec_in)`, covering `0..total_edited_frames` continuously with zero micro-gaps).
   - Link every `(V1, A1)` and `(V2, A2)` pair via `tl.SetClipsLinked([v_it, a_it], True)` in `<= 90`-pair batches.

5. **Verification & Save**:
   - Assert `V1 + V2` and `A1 + A2` equal the exact B-roll cue count, span `(0, total_edited_frames)` with **`gaps == []`** and **`overlaps == []`**, **`A3`/`A4`/`A7+` have `0` spilled clips**, `V5` is disabled (`False`), all `Blue` markers remain snapped to B-roll `rec_in` frames, and `resolve.GetProjectManager().SaveProject() == True`.
