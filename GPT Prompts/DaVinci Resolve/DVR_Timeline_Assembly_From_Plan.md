# DAVINCI RESOLVE TIMELINE ASSEMBLY FROM OFFLINE PLAN (`.drt` TEMPLATE SINGLE SOURCE OF TRUTH)

You are acting as a DaVinci Resolve Automation Engineer. Your mission is to bootstrap or update a DaVinci Resolve Studio timeline directly from validated offline pipeline artifacts (`03_Transcripts/*cutlist*.json`, `03_Transcripts/*_broll_plan.json`, `03_Transcripts/*_minimal_broll_plan.json`, `02_Footage/Images/`, and/or `04_Timelines/Markers/*_chapter_markers.edl`) using the `DaVinci Resolve` MCP (`run_script`, or the official `DaVinciResolveScript` module in `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules` when MCP is disconnected while Resolve is open).

Always run Python scripts with `sys.stdout.reconfigure(encoding='utf-8')` and unbuffered output (`python -u`).

---

### QUICK MODE SELECTION (Auto-Detect From Plan Artifacts or Explicit Caller Mode)

Select the assembly layout automatically from the active plan/arguments:
- **Mode 1 — Full (`100%`) Checkerboard B-Roll (`*_broll_plan.json` / `OTIO_FCPXML_B_Roll_Spotting_Pipeline.md`):**
  - Wall-to-wall B-roll alternating on **`V1`/`A1` (Odd)** and **`V2`/`A2` (Even)** across `0..total_edited_frames` (`0` gaps).
  - Camera A-Roll placed on **`V5`** (`tl.SetTrackEnable("video", 5, False)` so `V1`/`V2` B-roll shows cleanly) + **`A5`/`A6`**.
- **Mode 2 — Minimal Intercut B-Roll (`*_minimal_broll_plan.json` / `OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md`):**
  - Monologue-primary timeline where **Camera A-Roll MUST stay enabled (`True`)** as the visual backbone, and sparse hybrid cutaways (video + optional stills) sit **above** the enabled Camera track so gaps automatically reveal the speaker:
    - Auto-detect where Camera A-Roll lives: if existing Camera clips sit on **`V5`** (`tl.SetTrackEnable("video", 5, True)`), place sparse primary cutaways on **`V6`** and secondary contrast pairs on **`V7`** (keeping `V8` Look/Adjustment & `V9` Motion Graphics untouched above).
    - If initializing a fresh timeline or existing Camera clips sit on **`V1`** (`tl.SetTrackEnable("video", 1, True)`), place sparse primary cutaways on **`V2`** and secondary contrast pairs on **`V3`**.
  - Route linked `0 dB` **video** cutaway audio to **`A1`/`A2`** (`0` audio items spawned for still-image cutaways).
- **Mode 3 — Monologue-Only / Adaptive A-Roll (`*cutlist*.json` / `OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md`):**
  - Camera A-Roll enabled (`True`) on **`V5`** (or **`V1`**) with linked vocals on **`A5`/`A6`** (or `A1` Stereo for standard 2-ch cameras).

---

### PHASE 0: TEMPLATE TIMELINE, SAFETY BACKUP & DELIVER `TargetDir` (NEVER `CreateEmptyTimeline`)

1. **Safety Backup on Existing Timelines**:
   - When modifying an already-populated timeline, **always duplicate a backup first**:
     ```python
     backup_tl = tl.DuplicateTimeline(f"{tl.GetName()} - Backup Before Visuals")
     assert backup_tl is not None
     project.SetCurrentTimeline(tl)
     ```
   - On non-destructive **Mode 1** B-roll refreshes, clear **only** `V1`/`V2` and `A1`/`A2`, leaving `V5`/`A5`/`A6`, `V8` Adjustment Clips, and existing `Blue` markers intact.
   - On **Mode 2** sparse intercut assembly/refresh over an existing A-roll timeline, ensure the Camera track (`V1` or `V5`) stays **`enabled=True`**, clear only the target overlay video tracks (`V2`/`V3` or `V6`/`V7`) and `A1`/`A2` (preserving any `V8` Adjustment Clips, `V9` Motion Graphics, `V4 Film Simulation`, and Camera vocals on `A5`/`A6`).

2. **Mandatory Studio `.drt` Import for New Projects / Timelines (NEVER `CreateEmptyTimeline`)**:
   - Name the project after `<proj_dir>`, set Master Project Settings (`timelineResolutionWidth`, `timelineResolutionHeight`, e.g., `1920x1080`, `timelineFrameRate="24"`, `timelinePlaybackFrameRate="24"`).
   - Create standard Media Pool bins (`02_Footage/Camera`, `02_Footage/B-Roll`, `02_Footage/Images`, `04_Timelines`, `05_GFX_Audio`).
   - Always import **`f:\GitHub\Small-Scripts\DaVinci Resolve\1. Assembly 24p HDR.drt`** (or the matching `SDR` / `60p` studio `.drt`) into `04_Timelines` via `mp.ImportTimelineFromFile(...)` (`startFrame=0`, `12` video tracks, `13` Fairlight audio tracks), activate it (`project.SetCurrentTimeline(tl)`), and immediately rename it by replacing `"Assembly"` with `project.GetName()`:
     ```python
     tl.SetName(tl.GetName().replace("Assembly", project.GetName()))
     ```
   - **Never call `mp.CreateEmptyTimeline(...)` unless explicitly requested.**

3. **CRITICAL — Set & Verify Deliver `TargetDir` AFTER Timeline Activation**:
   - Calling `project.SetRenderSettings({"TargetDir": ...})` before activating the `.drt` timeline is dropped/reset by Resolve.
   - Always set and verify Deliver `TargetDir` to `<proj_dir>\06_Renders` **after** `project.SetCurrentTimeline(tl)` (and re-apply before final `SaveProject()`):
     ```python
     ok_render = project.SetRenderSettings({"TargetDir": r"<proj_dir>\06_Renders"})
     job_id = project.AddRenderJob()
     job = [j for j in project.GetRenderJobList() if j["JobId"] == job_id][0]
     assert job["TargetDir"] == r"<proj_dir>\06_Renders"
     project.DeleteRenderJob(job_id)
     ```

---

### PHASE 1: BATCHED IMPORT & DYNAMIC MULTI-STREAM `SetAudioMapping` (ZERO COMMENTARY SPILL)

1. **`10s` MCP Timeout Batching Guard & Media Pool Matching**:
   - Call `mp.ImportMedia(...)` in batches of **`<= 5–6` files per call** into the target bin (`02_Footage/B-Roll`, `02_Footage/Camera`, or `02_Footage/Images`).
   - Match existing Media Pool clips strictly by clip property `Type` (`"Video + Audio"` / `"Video"` for B-roll & camera clips; `"Still"` for `.jpg`/`.png` stills) so proxy duplicates or wrong types never match.

2. **Dynamic Multi-Stream `SetAudioMapping` (NEVER Hardcode `6` Channels)**:
   - Blu-ray/movie `.mp4`/`.mkv` rips frequently embed `2–4` audio streams (`12`, `18`, or `24` total channels — director commentary, foreign dubs, stereo downmixes). Hardcoding `"embedded_audio_channels": 6` fails silently and spills commentary/dub streams onto `A3–A8`.
   - On **every** video B-roll `MediaPoolItem`, dynamically inspect `GetAudioMapping()` and map **only track `"1"`** (`"5.1"` `[1,2,3,4,5,6]`, `"Stereo"` `[1,2]`, or `"Mono"` `[1]`), asserting `SetAudioMapping(...) == True` **before** appending:
     ```python
     orig = json.loads(mpi.GetAudioMapping())
     emb = orig.get("embedded_audio_channels", 6)
     layout = [1, 2, 3, 4, 5, 6] if emb >= 6 else ([1, 2] if emb == 2 else [1])
     ch_type = "5.1" if len(layout) == 6 else ("Stereo" if len(layout) == 2 else "Mono")
     ok = mpi.SetAudioMapping(json.dumps({
         "embedded_audio_channels": emb,
         "linked_audio": {},
         "track_mapping": {"1": {"channel_idx": layout, "mute": False, "type": ch_type}}
     }))
     assert ok, f"SetAudioMapping failed on {mpi.GetName()}"
     ```
   - On **36-channel OBS Camera `.mkv` clips**, dynamically map track `"1"` to `[25]` (`"Mono"`, `A5 Vocal 1`), and map track `"2"` to `[31]` (`"Mono"`, `A6 Vocal 2`) **only** when stream `0:a:5` has active signal (`max_volume > -50.0 dB`) so zero spill hits `A7–A10`.

---

### PHASE 2: BATCHED TIMELINE APPEND, AUDIO ROUTING & STILL HANDLING

1. **Camera A-Roll Placement (When Importing From `cutlist.json`)**:
   - **Rule for 36-ch OBS `.mkv` Clips**: Do **not** pass `"trackIndex"`/`"recordFrame"` when letting `.drt`/auto-routing land Video on `V1` and OBS Streams 5/6 on `A5`/`A6` (then purge unwanted `A1–A4` OBS tracks). When placing Camera A-Roll onto explicit track `V5` alongside `A5`/`A6` with `SetAudioMapping` pre-configured, batch `<= 35` events per `AppendToTimeline` call, link `(CameraV, A5[, A6])`, and verify `0` spill onto `A7–A10`.
   - Enforce **`V5` disabled (`False`) in Mode 1**; enforce **Camera track enabled (`True`) in Mode 2 & Mode 3**.

2. **B-Roll Video Placement (`100%` Speed, Explicit Linking & Zero Spill)**:
   - Batch `mp.AppendToTimeline(...)` in chunks of **`<= 36–45` cues** (`<= 72–90` video+audio items per call), ensuring `(endFrame - startFrame) == (rec_out - rec_in)`.
   - Place Odd/Primary cues on `V1`/`A1` (Mode 1) or `V2`/`A1` / `V6`/`A1` (Mode 2), and Even/Secondary contrast cues on `V2`/`A2` (Mode 1) or `V3`/`A2` / `V7`/`A2` (Mode 2).
   - Keep B-roll audio **enabled at `0 dB`** on `A1`/`A2` unless muted by user preference, and purge any accidental residual items on `A3`/`A4`/`A7+`.
   - Link every `(V_clip, A_clip)` pair explicitly via `tl.SetClipsLinked([v_it, a_it], True)` in batches of **`<= 90` pairs per call**.

3. **Hybrid Still-Image Cutaways (`Mode 2` Stills & Archival Inserts)**:
   - Set **`SCALE_FIT` (`Scaling = 2.0`, `CropLeft = CropRight = CropTop = CropBottom = 0.0`)** and mild Dynamic Zoom (`DynamicZoomEnabled = True`) — stills are pre-staged on `tl_w x tl_h` `#04060A` obsidian mattes so no speaker face/hands peek around margins.
   - Apply `10f` `Blur Dissolve` transitions at head/tail where handles allow (hard-cutting only if zero handles exist).
   - **CRITICAL Resolve `< 120f` Still Bug Workaround**: Resolve ignores `endFrame < 120` when appending a `"Still"` clip and forces a `120f` duration. Immediately after appending each `< 120f` still, inspect `cur_dur = it.GetDuration()` and trim via:
     ```python
     if cur_dur != target_dur:
         ok = it.SetRightOffset(int(it.GetRightOffset()) + (cur_dur - target_dur))
         assert ok and it.GetDuration() == target_dur
     ```

4. **Chapter Markers (`Blue`, Dynamic `tl.GetStartFrame()` Offset & Conditional `Outro`)**:
   - Parse `04_Timelines/Markers/<stem>_chapter_markers.edl` (`00:00:00:00`-based to match `.drt` `start=0`, or legacy `01:00:00:00`).
   - Compute `tc_offset` dynamically against `tl.GetStartFrame()` (`-86400` if `markers[0][0] >= 86400 and tl.GetStartFrame() == 0`, else `0`) so every marker lands inside `[0, max_end_frame]` (`unsnapped=[]`).
   - **Conditional Closing `Outro` Rule:** Keep any verified closing `Outro` marker snapped cleanly to the spoken CTA boundary; if no spoken sign-off/CTA exists, **never invent a dummy `Outro` marker**.

---

### PHASE 3: VERIFICATION GATE, COMPOSITE QA & SAVE PROJECT

1. **Automated Timeline Integrity Assertions (Run Before Saving)**:
   - Assert exact cue counts across target B-roll video tracks and linked audio tracks, plus **`0` overlaps**.
   - **Mode 1 Extra Gate**: Assert `V1 + V2` span `(0, total_edited_frames)` with **`gaps == []`**, and **`V5` is `False`**.
   - **Mode 2 Extra Gate**: Assert **Camera track (`V1` or `V5`) is `True`**, B-roll tracks sit cleanly above Camera (`V2`/`V3` or `V6`/`V7`) and below `V8`/`V9`, stills have exact `target_dur` (`< 120f` trimmed via `SetRightOffset`), and `0` audio items exist on `A1`/`A2` for still cues.
   - **End-Frame Check Warning**: Check `max(it.GetEnd())` across content tracks (`V1`/`V2`/`V5`/`V6`/`V7`) rather than relying solely on `tl.GetEndFrame()`, because pre-built `.drt` Adjustment Clips on **`V8`** can extend past `total_edited_frames`.
   - Assert **`A3`, `A4`, and `A7+` have `0` spilled audio clips**.
   - Assert `Markers` count matches EDL (`unsnapped == []`).

2. **Visual Composite Still QA (`ExportCurrentFrameAsStill`)**:
   - Sample representative frames (on-camera anchors, B-roll video cutaways, `< 120f` trimmed stills, `[Archival Still]` plates, and `V9` MG overlays if present), export composite JPGs via `tl.ExportCurrentFrameAsStill(...)`, and inspect them via `read_file` when multimodal vision is available.

3. **Save Project & Report Exact Verified State**:
   - Re-verify Deliver `TargetDir` (`<proj_dir>\06_Renders`), call **`save_ok = resolve.GetProjectManager().SaveProject()`**, assert `save_ok == True`, and report exact verified clip counts, track states, marker count, and `SaveProject` status.
