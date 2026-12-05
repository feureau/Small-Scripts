# DAVINCI RESOLVE TIMELINE ASSEMBLY FROM OFFLINE PLAN (`.drt` TEMPLATE SINGLE SOURCE OF TRUTH)

You are acting as a DaVinci Resolve Automation Engineer. Your mission is to bootstrap or update a DaVinci Resolve Studio timeline directly from validated offline pipeline artifacts (`03_Transcripts/*cutlist*.json`, `03_Transcripts/*_broll_plan.json`, `03_Transcripts/*_minimal_broll_plan.json`, `02_Footage/Images/`, and/or `04_Timelines/Markers/*_chapter_markers.edl`) using the `DaVinci Resolve` MCP (`run_script`, or the official `DaVinciResolveScript` module in `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules` when MCP is disconnected while Resolve is open).

Always run Python scripts with `sys.stdout.reconfigure(encoding='utf-8')` and unbuffered output (`python -u`).

---

### QUICK MODE SELECTION (Auto-Detect From Plan Artifacts or Explicit Caller Mode)

Use the selected layout in the active approved plan or explicit user request. If planning a new visual pass, follow the [visual treatment choices](../EDLFCPX/OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md#confirm-the-visual-treatment) and ask only about open choices before selecting a layout.
- **Mode 1 — Full (`100%`) Checkerboard B-Roll (`*_broll_plan.json` / `OTIO_FCPXML_B_Roll_Spotting_Pipeline.md`):**
  - Use the [full checkerboard Resolve delivery](#full-checkerboard-resolve-delivery) for the saved `-top` and `-bot` timelines. Alternate B-roll cues on **`V1`/`A1` (Odd)** and **`V2`/`A2` (Even)** across `0..total_edited_frames` (`0` gaps).
  - Camera A-Roll placed on **`V5`** (`tl.SetTrackEnable("video", 5, False)` so `V1`/`V2` B-roll shows cleanly) + **`A5`/`A6`**.
- **Mode 2 — Minimal Intercut B-Roll (`*_minimal_broll_plan.json` / `OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md`):**
  - Monologue-primary timeline where **Camera A-Roll MUST stay enabled (`True`)** as the visual backbone, and sparse hybrid cutaways (video + optional stills) sit **above** the enabled Camera track so gaps automatically reveal the speaker:
    - Auto-detect where Camera A-Roll lives: if existing Camera clips sit on **`V5`** (`tl.SetTrackEnable("video", 5, True)`), place sparse primary cutaways on **`V6`** and secondary contrast pairs on **`V7`** (keeping `V8` Look/Adjustment & `V9` Motion Graphics untouched above).
    - If initializing a fresh timeline or existing Camera clips sit on **`V1`** (`tl.SetTrackEnable("video", 1, True)`), place sparse primary cutaways on **`V2`** and secondary contrast pairs on **`V3`**.
  - Route linked `0 dB` **video** cutaway audio to **`A1`/`A2`** (`0` audio items spawned for still-image cutaways).
- **Mode 3 — Monologue-Only / Adaptive A-Roll (`*cutlist*.json` / `OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md`):**
  - Camera A-Roll enabled (`True`) on **`V5`** (or **`V1`**) with linked vocals on **`A5`/`A6`** (or `A1` Stereo for standard 2-ch cameras).

  - Select the OTIO and cutlist revision identified by the [monologue take and playback review](../EDLFCPX/OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md#monologue-take-and-playback-review). Verify event count and total frames before assembly. If the live timeline contains subsequent manual edits, preserve it and conform the reviewed revision in a separate timeline.
  - Test the actual source-to-timeline frame mapping on a long clip and an internal trim. Match the offline playback rate and preserve pitch where a conform is required. Read back every event's source identity, source in/out, record span and linked vocal span, accounting for the timeline start frame. Verify the selected inputs are centered and review timecodes point into the saved, active timeline. Carry the open listening decisions forward with that timeline name.

---

### SINGLE-TIMELINE RESOLVE DELIVERY

Use one **1920 × 1080** timeline for monologue-only, partial B-roll, or motion graphics with either. Keep the approved frame rate and color management. Add cutaways and graphics to the same timeline and keep the presenter visible in the gaps. Only an approved 100% checkerboard uses the `-top` / `-bot` pair. If graphics are also approved for a full checkerboard, match the target B-roll timeline's actual canvas.

### SHARED MEDIA POOL ORGANIZATION

Keep `04_Timelines` for timelines. Put used recordings in `02_Footage/Camera`, film and episode sources in `02_Footage/B-Roll` grouped by franchise or series where useful, stills in `02_Footage/Images`, generators in `Effects and Generators`, and graphics renders in `05_GFX_Audio/Motion Graphics`. Reuse established per-part bins in legacy projects. Match existing media by exact path and compatible type before importing. If an import creates surplus same-path recordings, check all live timeline references before moving unused copies to `Camera/Import Copies`. Verify references after reorganizing.

### FULL CHECKERBOARD RESOLVE DELIVERY

Use the edited Excited for Avengers Doomsday pair as the reference for Mode 1. Validate the offline OTIO first and use the approved live monologue assembly as the source of truth for any subsequent manual trims, effects, links and audio routing. Build from the matching studio .drt. Duplicate the reviewed assembly for the B-roll timeline before changing its track states or dimensions.

- **`<project>-top`** is the full-width reference assembly. For the 24p HDR template, use 1920 × 1080 for the timeline and output, starting at 00:00:00:00. Keep the approved camera edit on V5, the linked centered vocals on A5 and optional independent A6, and the existing Film Look layer on V7. Leave V1/V2 and A1/A2 empty. Leave all video and audio tracks disabled in the saved reference state, as in the edited pair. Preserve the clips and their link groups.
- **`<project>-bot`** is the active B-roll timeline. For the 24p HDR template, set both timeline and output to 960 × 1080 at the same 24 fps and start as `-top`. Preserve the template's HDR color management and scale-to-crop input behavior. Keep the same camera and vocal edits and exact end frame as `-top`. Hide V5 and V7. Enable A5 and the independent A6 input when used. Copy the channel mapping from the approved assembly. Embedded channel 11 was verified for this project, so confirm the mapping independently on a new project.
- Put only continuous film or episode B-roll on V1/V2 with matching linked original audio on A1/A2. Preserve the alternating **cue** ranges and split picture and audio together at verified internal source shot changes. Each resulting shot stays on its parent cue's track. Scope scene detection to the B-roll, or detect the source changes offline and apply them only to those linked pairs. Check that the resulting subdivisions reassemble each planned cue without a jump in record or source time. Cadence and shot count follow the source and narration.
- Keep clip scaling on **Project Settings**. Verify baked-in bars and center-crop framing at the actual 960 × 1080 dimensions. Apply uniform Transform Zoom only when needed. Keep the HDR template's `1_const_sat_den` adjustment enabled on V8, with its original `ContSat` grade, trimmed to the exact dialogue span. Reuse the adjustment from the studio template if it is missing in the reviewed assembly. Keep optional slides on V3 where specified by the cues and leave V4 free.
- Keep both timelines in `04_Timelines` and open `-bot` when finished. Follow the shared Media Pool organization.

### PHASE 0: TEMPLATE TIMELINE, SAFETY BACKUP & DELIVER `TargetDir` (NEVER `CreateEmptyTimeline`)

Export and validate the OTIO before applying an offline plan in Resolve. Use the [source cue and scouting rules](../EDLFCPX/OTIO_FCPXML_B_Roll_Spotting_Pipeline.md#cue-list-and-source-scouting). For full checkerboard, use V3 for slides and V5 for the hidden camera. Preserve any intentionally linked silent slide audio on A3.

1. **Safety Backup on Existing Timelines**:
   - For a populated single-timeline assembly, export a .drt recovery copy inside the project before inserting visuals. Keep the approved edit as the sole delivered timeline. In Mode 1, preserve the reviewed reference and work on `-bot`.
   - On non-destructive **Mode 1** B-roll refreshes, clear **only** `V1`/`V2` and `A1`/`A2`, leaving `V5`/`A5`/`A6`, `V8` Adjustment Clips, and existing `Blue` markers intact.
   - On **Mode 2** sparse intercut assembly/refresh over an existing A-roll timeline, ensure the Camera track (`V1` or `V5`) stays **`enabled=True`**, clear only the target overlay video tracks (`V2`/`V3` or `V6`/`V7`) and `A1`/`A2` (preserving any `V8` Adjustment Clips, `V9` Motion Graphics, `V4 Film Simulation`, and Camera vocals on `A5`/`A6`).

2. **Mandatory Studio `.drt` Import for New Projects / Timelines (NEVER `CreateEmptyTimeline`)**:
   - Name the project after `<proj_dir>`, set Master Project Settings (`timelineResolutionWidth`, `timelineResolutionHeight`, e.g., `1920x1080`, `timelineFrameRate="24"`, `timelinePlaybackFrameRate="24"`).
   - Apply the [shared Media Pool organization](#shared-media-pool-organization) before importing.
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
   - Use the selected dialogue mapping from the cutlist. Flatten each chosen stream/channel using the actual preceding stream channel counts. Write one-based physical indices in Resolve audio mapping and zero-based stream/channel indices in OTIO.
   - **OBS dialogue inputs.** Probe stream order, available channels and signal. Center the selected A5 input and optional independent A6 input, and verify each timeline clip after linking. Doctor Strange in Doomsday explicitly uses embedded channel 11 on A5. Other projects use their own verified inputs.

---

### PHASE 2: BATCHED TIMELINE APPEND, AUDIO ROUTING & STILL HANDLING

1. **Camera A-Roll Placement (When Importing From `cutlist.json`)**:
   - **Rule for 36-ch OBS `.mkv` Clips**: Do **not** pass `"trackIndex"`/`"recordFrame"` when letting `.drt`/auto-routing land Video on `V1` and OBS Streams 5/6 on `A5`/`A6` (then purge unwanted `A1–A4` OBS tracks). When placing Camera A-Roll onto explicit track `V5` alongside `A5`/`A6` with `SetAudioMapping` pre-configured, batch `<= 35` events per `AppendToTimeline` call, link `(CameraV, A5[, A6])`, and verify `0` spill onto `A7–A10`.
   - Enforce **`V5` disabled (`False`) in Mode 1**; enforce **Camera track enabled (`True`) in Mode 2 & Mode 3**.

2. **B-roll placement, source timing and links**:
   - Keep B-roll clip scaling on **Project Settings** (`resolve.SCALE_USE_PROJECT`). Verify the value on the applied clips without changing timeline-wide scaling.
   - Read `<source stem> - Framing.json` alongside each source. Confirm the file identity and checked framing range. For verified baked-in top and bottom bars, apply the smallest uniform **Transform Zoom** (`ZoomX` and `ZoomY`) that clears them. A stored zoom applies to the timeline dimensions and input scaling it records. Check other timelines or differently framed excerpts before reusing it. Spot-check clean top and bottom edges and subject framing after applying the zoom. Wide sources with active picture to the file edges use the project's input scaling.
   - Use the OTIO conform rate for each source and preserve pitch when applying a speed conversion.
   - Batch `mp.AppendToTimeline(...)` in chunks of **`<= 36–45` cues** (`<= 72–90` video+audio items per call), ensuring `(endFrame - startFrame) == (rec_out - rec_in)`.
   - Place Odd/Primary cues on `V1`/`A1` (Mode 1) or `V2`/`A1` / `V6`/`A1` (Mode 2), and Even/Secondary contrast cues on `V2`/`A2` (Mode 1) or `V3`/`A2` / `V7`/`A2` (Mode 2).
   - Keep B-roll audio **enabled at `0 dB`** on `A1`/`A2` unless muted by user preference, and purge any accidental residual items on `A3`/`A4`/`A7+`.
   - Link every `(V_clip, A_clip)` pair explicitly via `tl.SetClipsLinked([v_it, a_it], True)` in batches of **`<= 90` pairs per call**.

3. **Hybrid Still-Image Cutaways (`Mode 2` Stills & Archival Inserts)**:
   - Use Project Settings scaling and keep the full-frame opaque matte at timeline dimensions. Apply the intended framing and mild Dynamic Zoom to stills where requested.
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
   - Assert exact cue counts across target B-roll video and linked audio tracks, plus **`0` overlaps**. For subdivided Mode 1 cues, compare the parent count to the plan and the linked picture and audio counts at the shot level.
   - **Mode 1 coverage.** Check the two timeline names, dimensions, output dimensions, shared start/end, and exact matching camera and dialogue edit. Audit the reference track states. On `-bot`, hide V3 during the coverage check. Confirm V1/V2 have no gaps or overlaps through the last edited frame. Confirm the parent cues alternate and each subdivided shot stays on its cue's track. Check matching linked A1/A2 source and record ranges and enabled native audio at 0 dB. Restore V3 visibility and confirm V5 and V7 are disabled and V8 spans exactly the edit. Inspect the active picture at the new framing and verify that `04_Timelines` contains only timelines.
   - **Mode 2 Extra Gate**: Assert **Camera track (`V1` or `V5`) is `True`**, B-roll tracks sit cleanly above Camera (`V2`/`V3` or `V6`/`V7`) and below `V8`/`V9`, stills have exact `target_dur` (`< 120f` trimmed via `SetRightOffset`), and `0` audio items exist on `A1`/`A2` for still cues.
   - Compare the saved timeline's start and end with the OTIO and cutlist. Check each clip’s source and record bounds using the effective source and timeline rates. If a template-only adjustment extends beyond the edit, trim it or remove the unused placeholder from the new assembly so the timeline ends on the final planned frame.
   - Verify A3 contains only explicitly planned slide audio. Check A4 and A7+ for accidental spill.
   - Assert `Markers` count matches EDL (`unsnapped == []`).

2. **Visual Composite Still QA (`ExportCurrentFrameAsStill`)**:
   - Sample representative frames (on-camera anchors, B-roll video cutaways, `< 120f` trimmed stills, `[Archival Still]` plates, and `V9` MG overlays if present), export composite JPGs via `tl.ExportCurrentFrameAsStill(...)`, and inspect them via `read_file` when multimodal vision is available.

3. **Save Project & Report Exact Verified State**:
   - Re-verify Deliver `TargetDir` (`<proj_dir>\06_Renders`), call **`save_ok = resolve.GetProjectManager().SaveProject()`**, assert `save_ok == True`, and report exact verified clip counts, track states, marker count, and `SaveProject` status.
