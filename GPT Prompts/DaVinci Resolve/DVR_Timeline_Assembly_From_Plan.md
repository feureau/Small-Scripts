> **Before execution, read the [shared frame-rate contract](../EDLFCPX/OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

# DAVINCI RESOLVE TIMELINE ASSEMBLY FROM OFFLINE PLAN (`.drt` TEMPLATE SINGLE SOURCE OF TRUTH)
> **Governing Skill:** [davinci-resolve-assembly](../skills/EDLFCPX/davinci-resolve-assembly/SKILL.md) — prefer `speech_edit_engine assemble-resolve` / `assemble-from-otio` / `place-gfx` / `audit-resolve` over ad-hoc scratch scripts, and use `-vertbot` (or `-bot`) for vertical duo deliverables.
> **Required workflow** — Read the [shared Resolve interchange and speech safeguards](../EDLFCPX/OTIO_Resolve_Interoperability.md) before execution. Match native paths against all relevant bins and compare actual presenter trims before placing layers. Preserve the imported template and manual edits. This takes precedence over conflicting defaults below.


For presenter edits, apply [shared presenter pacing](../EDLFCPX/OTIO_Shared_Speech_Editing_Engine.md#presenter-pacing-from-natural-delivery) before visual timing and after live revisions. Natural cadence overrides all fixed padding and silence budgets below. Measure clean uninterrupted examples from this speaker and session first. Use the shared fallback ranges only where evidence is insufficient. Preserve deliberate holds.

You are acting as a DaVinci Resolve Automation Engineer. Your mission is to bootstrap or update a DaVinci Resolve Studio timeline directly from validated offline pipeline artifacts (`03_Transcripts/*cutlist*.json`, `03_Transcripts/*_broll_plan.json`, `03_Transcripts/*_minimal_broll_plan.json`, `02_Footage/Images/`, and/or `04_Timelines/Markers/*_chapter_markers.edl`) using the `DaVinci Resolve` MCP (`run_script`, or the official `DaVinciResolveScript` module in `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules` when MCP is disconnected while Resolve is open).

Always run Python scripts with `sys.stdout.reconfigure(encoding='utf-8')` and unbuffered output (`python -u`).

---

### QUICK MODE SELECTION (Auto-Detect From Plan Artifacts or Explicit Caller Mode)

Use the selected layout in the active approved plan or explicit user request. If planning a new visual pass, follow the [visual treatment choices](../EDLFCPX/OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md#confirm-the-visual-treatment) and ask only about open choices before selecting a layout.
- **Mode 1 — Full (`100%`) Checkerboard B-Roll (`*_broll_plan.json` / `OTIO_FCPXML_B_Roll_Spotting_Pipeline.md`):**
  - Use the [full checkerboard Resolve delivery](#full-checkerboard-resolve-delivery) for the saved `-top` and `-bot` timelines. Alternate B-roll cues on **`V1`/`A1` (Odd)** and **`V2`/`A2` (Even)** across `0..total_edited_frames` (`0` gaps).
  - Both timelines carry matching B-roll pairs and the approved camera on `V5` with linked vocals on `A5` and optional independent `A6`. Preserve the imported template’s track and mixer settings on both.
- **Mode 2 — Minimal Intercut B-Roll (`*_minimal_broll_plan.json` / `OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md`):**
  - Use one 1920 × 1080 timeline. Keep the presenter visible between partial cutaways and keep its linked vocals on the configured narration tracks.
    - In the standard partial B-roll layout, put the narration camera on `V5` and the cutaway picture on `V6`. Put back-to-back comparison clips on `V6` in sequence. Preserve any Look/Adjustment and motion graphics tracks.
    - For an existing custom layout, check that `V6` can sit above the camera before placing cutaways. Preserve the existing edit and use an explicitly approved video track if the standard track is unavailable.
  - Route each partial video cutaway’s linked original audio to **`A3`**, with the same source and record bounds as the `V6` picture. Keep it enabled, preserve the source channel layout and the imported `A3` mixer settings, and apply the planned mix at clip level. Stills have no audio item.
- **Mode 3 — Monologue-Only / Adaptive A-Roll (`*cutlist*.json` / `OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md`):**
  - Camera A-Roll enabled (`True`) on **`V5`** (or **`V1`**) with linked vocals on **`A5`/`A6`** (or `A1` Stereo for standard 2-ch cameras).

  - Select the verified `cutlist.json` and `edited_words.json` revision identified by the [monologue take and playback review](../EDLFCPX/OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md#monologue-take-and-playback-review) (`.otio` is optional archival output, not required for Resolve assembly). Verify event count and total frames before assembly. If the live timeline contains subsequent manual edits, preserve it and conform the reviewed revision in a separate timeline.
  - Apply [conformed narration verification](#conformed-narration-verification). Read back every event's source identity, source in/out, record span and linked vocal span, accounting for the timeline start frame. Verify the selected inputs are centered and review timecodes point into the saved, active timeline. Carry the open listening decisions forward with that timeline name.

---

### CONFORMED NARRATION VERIFICATION

Applies whenever assembling or changing narration in any mode.

- Start from the audit-identified cutlist and OTIO revision. For mixed rates such as 23.976 source in a 24 fps timeline, test a long clip and an internal trim with recognizable speech. Account for inclusive and exclusive endpoints and fractional audio offsets. Match the reviewed playback rate and pitch.
- Read back every narration event’s source file, effective source in/out, subframe-aware timeline start/end, link, track and source-channel mapping. Compare picture and vocal spans with the reviewed manifest in time units at their respective rates. Matching filenames, clip counts and gapless record ranges cannot establish matching speech. Investigate every mismatch before claiming a match.
- Audition the conformed narration through Resolve when playback is available. Otherwise reconstruct the review audio from the actual readback and selected input. Decode the current joins and continuous dialogue, rechecking both raw handles for anomalies. Check the actual pause from the outgoing release to the incoming onset. Mark unresolved repeats, clipped words, excess pauses and spoken slips at their current timeline timecodes with a short listening cue. Report machine review and end-to-end listening separately. If two timelines have identical narration edits and playback, share the speech review and verify the layout and mixer independently.
- After any trim, ripple, relink, channel change, or re-conform, refresh the readback and compare it with the last reviewed revision. Preserve editorial changes, use the current timeline’s timecodes for all review notes, and recheck the changed speech and adjoining cuts. If only record positions move with identical source ranges and playback, remap the review timecodes to the active timeline. Report open listening items against the saved timeline and revision.

### SINGLE-TIMELINE RESOLVE DELIVERY

Use one **1920 × 1080** timeline for monologue-only, partial B-roll, or motion graphics with either. Keep the approved frame rate and color management. Add cutaways and graphics to the same timeline and keep the presenter visible in the gaps. Only an approved 100% checkerboard uses the `-top` / `-bot` pair. If graphics are also approved for a full checkerboard, match the target B-roll timeline's actual canvas.

### PRESERVE THE IMPORTED HDR TRACK AND MIXER SETTINGS

When conforming into `1. Assembly <rate> <HDR-or-SDR>`, capture the actual imported timeline’s track and Fairlight configuration before adding media, duplicating, or importing an offline edit. Use that configuration on both saved timelines.

- Preserve track order, names, formats, enabled and locked states, mute and solo states, panners, faders, channel routing, inserts, EQ, dynamics, automation, and bus assignments, formats and processing. Apply a different setting only when the user explicitly requests that override for the current project.
- Handle source-channel mapping separately from destination-track format. A six-channel B-roll source can feed the template’s 5.1.2 track using its original channels. A5 uses the template’s mono track format while the selected embedded narration channel comes from the recording. `SetAudioMapping` configures the source clip. Preserve the destination track format and the template’s mixer, including track and bus pan.
- Use the offline interchange for edit timing, source selection and links. When conforming to the imported template, apply its track states and mixer in place of any offline presentation defaults. A standalone OTIO or XML import can bring its own track configuration. Conform onto the template and verify after any operation that can change track state or routing.
- Activate each finished timeline before comparing track settings with the imported template. Confirm the Fairlight track and bus setup independently of per-clip pan and source mapping. Restore and recheck the imported settings if the conform changes them. Report any settings that cannot be confirmed from the available readback.

### SHARED MEDIA POOL ORGANIZATION

Keep `04_Timelines` for timelines. Put used recordings in `02_Footage/Camera`, film and episode sources in `02_Footage/B-Roll` grouped by franchise or series where useful, stills in `02_Footage/Images`, generators in `Effects and Generators`, and graphics renders in `05_GFX_Audio/Motion Graphics`. Reuse established per-part bins in legacy projects. Match existing media by exact path and compatible type before importing. If an import creates surplus same-path recordings, check all live timeline references before moving unused copies to `Camera/Import Copies`. Verify references after reorganizing.

### FULL CHECKERBOARD RESOLVE DELIVERY

Validate the canonical `cutlist.json` and B-roll plan first (export interchange if requested for review, handoff or archive). Use the actual imported `1. Assembly <rate> <HDR-or-SDR>` timeline as the track and mixer reference. Carry the approved camera and dialogue edits, clip effects, links, and source-channel mapping into both timelines. Apply the approved timeline and output dimensions to each.

- **`<project>-top`** is the full-width assembly. For the selected HDR template, use 1920 × 1080 for both timeline and output, starting at 00:00:00:00. Populate V1/V2 and A1/A2 with the full linked checkerboard. Keep the narration camera on V5 and its linked vocals on A5 and optional independent A6.
- **`<project>-bot`** is the narrow assembly. For the selected HDR template, use 960 × 1080 for both timeline and output at the same record rate and start time as `-top`. Preserve the HDR color management and scale-to-crop input behavior. Match the checkerboard, camera, dialogue edits, and end frame to `-top`.
- On both timelines, put continuous film or episode B-roll on V1/V2 with matching linked original audio on A1/A2. Preserve identical source and record ranges, alternating track placement, and picture-to-audio links. Use native audio layouts at 0 dB unless the user specifies a different mix. Preserve the alternating **cue** ranges and split picture and audio together at verified internal source shot changes. Each resulting shot stays on its parent cue's track. Scope scene detection to the B-roll, or detect the source changes offline and apply them only to those linked pairs. Check that the resulting subdivisions reassemble each planned cue without a jump in record or source time. Cadence and shot count follow the source and narration.
- Keep clip scaling on **Project Settings**. Check baked-in bars and inspect framing at both sizes. Apply uniform Transform Zoom where needed. Keep the template’s V7 Film Look and V8 `1_const_sat_den` adjustment with their original grades and track states. Trim the adjustment clip spans to the edit as needed. Keep optional slides on V3 where specified by the cues and leave V4 free.
- Keep both timelines in `04_Timelines` and open `-bot` when finished. Follow the shared Media Pool organization.

### PHASE 0: TEMPLATE TIMELINE, SAFETY BACKUP & DELIVER `TargetDir` (NEVER `CreateEmptyTimeline`)

Assemble directly onto the imported `.drt` timeline from the validated `cutlist.json` / B-roll plan (`edited_words.json`) — no `.otio` import step is required. Use the [source cue and scouting rules](../EDLFCPX/OTIO_FCPXML_B_Roll_Spotting_Pipeline.md#cue-list-and-source-scouting). For full checkerboard, use V3 for slides and V5 for the narration camera. Use the imported template’s saved V5 state on both timelines. Preserve any intentionally linked silent slide audio on A3.

1. **Safety Backup on Existing Timelines**:
   - For a populated single-timeline assembly, export a .drt recovery copy inside the project before inserting visuals. Keep the approved edit as the sole delivered timeline. In Mode 1, back up the affected timelines and preserve the approved camera and vocal edits while conforming the same checkerboard on both.
   - On non-destructive **Mode 1** B-roll refreshes, update both timelines and clear **only** `V1`/`V2` and `A1`/`A2`, leaving `V5`/`A5`/`A6`, `V8` Adjustment Clips, and existing `Blue` markers intact.
   - On a **Mode 2** refresh, update only the scoped partial cutaway picture and its linked audio. Move existing linked partial B-roll audio to `A3` at its current record position when migrating an earlier assembly. Verify the destination is clear before moving and preserve its link, source range, gain and pan. Keep the camera enabled and preserve unrelated clips and markers.

2. **Mandatory Studio `.drt` Import for New Projects / Timelines (NEVER `CreateEmptyTimeline`)**:
   - Name the project after `<proj_dir>`, set Master Project Settings (`timelineResolutionWidth`, `timelineResolutionHeight`, e.g., `1920x1080`, `timelineFrameRate=approved_rate_label`, `timelinePlaybackFrameRate=approved_playback_label`).
   - Apply the [shared Media Pool organization](#shared-media-pool-organization) before importing.
   - Always import **`f:\GitHub\Small-Scripts\DaVinci Resolve\1. Assembly <rate> HDR.drt`** (default to **`HDR`** unless SDR is explicitly requested; match `24p` vs `60p` to the cutlist rate) into `04_Timelines` via `mp.ImportTimelineFromFile(...)` (`startFrame=0`, `12` video tracks, `13` Fairlight audio tracks), activate it (`project.SetCurrentTimeline(tl)`), and immediately rename it by replacing `"Assembly"` with `project.GetName()`:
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
   - **OBS dialogue inputs.** Preflight the per-file stream and channel recorded in the canonical cutlist. Default to the verified raw OBS Track 6 mono channel (11 or 12 for six stereo streams) on A5; verify a separate input only when assigned to A6. Honor explicit project mappings. Apply and read back `SetAudioMapping` before appending. If the API cannot set it, use Clip Attributes with the verified channel and read back the result.

---

### PHASE 2: BATCHED TIMELINE APPEND, AUDIO ROUTING & STILL HANDLING

Preflight each unique source path, rate, media type and audio mapping. For multichannel B-roll, group the native source channels before placement (for example, one 5.1 source group feeding the template’s 5.1.2 track). Pilot each source/rate/layout combination, then append, link and read back placements in batches. Check returned item identities, missing items, exclusive record bounds, effective source edges, channel mapping and links after each batch. On retry, compare existing items with the plan so the batch can resume without duplicate clips or replacing manual edits.

1. **Camera A-Roll Placement & Post-Manual-Edit Preservation**:
   - **Multi-track OBS & Exclusive `endFrame`:** Use approved `rec_in` plus timeline origin as `recordFrame`. **`AppendToTimeline` `endFrame` is EXCLUSIVE (`endFrame = int(src_out)`, NEVER `src_out - 1`)** — subtracting `1` shortens every `V5`/`A5` clip by 1 frame and every `24p` B-roll clip in a `60p` timeline by 2–3 frames. Read back each event and verify `v5[i].GetStart() == v5[i-1].GetEnd()` (`0` gaps), `a5[i].GetStart() == a5[i-1].GetEnd()` (`0` gaps), and `0` spill onto `A6–A10`. Batch `<= 35` events per `AppendToTimeline` call (`trackIndex: 5`), immediately link every `(V5, A5)` pair via `tl.SetClipsLinked([v_it, a_it], True)`.
   - **Post-Manual-Edit Preservation Rule**: Once the user has manually edited clips or changed Clip Attributes on a live timeline, **never** delete and re-append downstream `A5` clips (re-appending resets timeline `Source Channel` overrides back to Media Pool Track 1). Use Resolve's native ripple delete `tl.DeleteClips(items, True)` so downstream Channel 11 attributes, `V5`+`A5` links, B-roll sync, and markers stay intact, and always save/restore the user's playhead (`tl.GetCurrentTimecode()` / `tl.SetCurrentTimecode(...)`).
   - In Mode 1, preserve the imported template’s V5 and vocal track states on both timelines. In Modes 2 and 3, use the camera as the visual backbone. Apply the imported template’s settings whenever working from that template.

2. **B-roll placement, source timing and links**:
   - Keep B-roll clip scaling on **Project Settings** (`resolve.SCALE_USE_PROJECT`). Verify the value on the applied clips without changing timeline-wide scaling.
   - Read `<source stem> - Framing.json` alongside each source. Confirm the file identity and checked framing range. For verified baked-in top and bottom bars, apply the smallest uniform **Transform Zoom** (`ZoomX` and `ZoomY`) that clears them. A stored zoom applies to the timeline dimensions and input scaling it records. Check other timelines or differently framed excerpts before reusing it. Spot-check clean top and bottom edges and subject framing after applying the zoom. Wide sources with active picture to the file edges use the project's input scaling.
   - Use the OTIO conform rate for each source and preserve pitch when applying a speed conversion.
   - Batch `mp.AppendToTimeline(...)` in chunks of **`<= 36–45` cues** (`<= 72–90` video+audio items per call) using **exclusive `endFrame = int(src_out)`** (NEVER `src_out - 1`), verifying actual returned timeline duration equals `rec_out - rec_in` and `0` unintended `< 10f` gaps between consecutive micro-clips.
   - Place Mode 1 checkerboard cues on `V1/A1` (odd) and `V2/A2` (even). Place Mode 2 video cutaways on `V6/A3` in chronological order, including back-to-back comparisons.
   - Use `0 dB` as the default B-roll clip gain unless the plan specifies a different mix. Preserve the imported track and bus settings for the destination tracks. Verify audio only appears on the destination tracks expected for the current mode.
   - Link every `(V_clip, A_clip)` pair explicitly via `tl.SetClipsLinked([v_it, a_it], True)` in batches of **`<= 90` pairs per call**.

3. **Hybrid Still-Image Cutaways (`Mode 2` Stills & Archival Inserts)**:
   - Use Project Settings scaling and keep the full-frame opaque matte at timeline dimensions. Apply the intended framing and mild Dynamic Zoom to stills where requested.
   - Apply `10f` `Blur Dissolve` transitions at head/tail where handles allow (hard-cutting only if zero handles exist).
   - **Still duration check** Inspect every inserted duration against the intended record hold. Correct observed padding only, then verify the result.
     ```python
     if cur_dur != target_dur:
         ok = it.SetRightOffset(int(it.GetRightOffset()) + (cur_dur - target_dur))
         assert ok and it.GetDuration() == target_dur
     ```

4. **Chapter Markers (`Blue`, Dynamic `tl.GetStartFrame()` Offset & Conditional `Outro`)**:
   - Parse `04_Timelines/Markers/<stem>_chapter_markers.edl` (`00:00:00:00`-based to match `.drt` `start=0`, or legacy `01:00:00:00`).
   - Compute `tc_offset` dynamically against `tl.GetStartFrame()` (convert from declared marker origin to timeline-relative frames) so every marker lands inside `[0, max_end_frame]` (`unsnapped=[]`).
   - **Conditional Closing `Outro` Rule:** Keep any verified closing `Outro` marker snapped cleanly to the spoken CTA boundary; if no spoken sign-off/CTA exists, **never invent a dummy `Outro` marker**.

---

### PHASE 3: VERIFICATION GATE, COMPOSITE QA & SAVE PROJECT

1. **Automated Timeline Integrity Assertions (Run Before Saving)**:
   - Assert exact cue counts across target B-roll video and linked audio tracks, plus **`0` overlaps**. For subdivided Mode 1 cues, compare the parent count to the plan and the linked picture and audio counts at the shot level.
   - **Mode 1 coverage.** Compare both timelines for identical V1/V2 and linked A1/A2 source and record ranges, track parity, and full coverage with zero gaps or overlaps. Verify the shared camera and dialogue cuts, both timeline and output sizes, and the exact start and end frames. Inspect checkerboard coverage independently of higher tracks and restore the imported track states after any temporary inspection changes. Activate each timeline and compare its saved track and mixer settings with the imported template, including V5/V7/V8 visibility, the A5 layout, A1/A2 formats, and track and bus panners and routing. Check the source channel mapping separately. Inspect framing at both sizes and confirm that `04_Timelines` contains only timelines.
   - **Mode 2 verification.** Check that the camera is enabled and visible between `V6` cutaways. Verify each video cutaway has exactly one linked audio item on `A3` with matching source and record bounds, the intended gain and enabled original audio. Check that stills are video-only and retain their planned duration. Verify the narration and template mixer against the approved layout.
   - Compare the saved timeline's start and end with the OTIO and cutlist. Check each clip’s source and record bounds using the effective source and timeline rates. If a template-only adjustment extends beyond the edit, trim it or remove the unused placeholder from the new assembly so the timeline ends on the final planned frame.
   - Complete [conformed narration verification](#conformed-narration-verification) for each timeline containing this edit. Report the cut revision and any listening still pending.
   - For Mode 1, verify A3 contains only explicitly planned slide audio. For Mode 2, verify the planned linked cutaway audio on A3 and check A1/A2 for spill from those cutaways. In all modes, check A4 and A7+ for accidental spill.
   - Assert `Markers` count matches EDL (`unsnapped == []`).

2. **Visual Composite Still QA (`ExportCurrentFrameAsStill`)**:
   - Sample representative frames (on-camera anchors, B-roll video cutaways, short trimmed stills, `[Archival Still]` plates, and `V9` MG overlays if present), export composite JPGs via `tl.ExportCurrentFrameAsStill(...)`, and inspect them via `read_file` when multimodal vision is available.

3. **Save Project & Report Exact Verified State**:
   - Re-verify Deliver `TargetDir` (`<proj_dir>\06_Renders`), call **`save_ok = resolve.GetProjectManager().SaveProject()`**, assert `save_ok == True`, and report exact verified clip counts, track states, marker count, and `SaveProject` status.
