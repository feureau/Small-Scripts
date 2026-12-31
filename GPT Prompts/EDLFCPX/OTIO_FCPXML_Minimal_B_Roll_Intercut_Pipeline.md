> **Before execution, read the [shared frame-rate contract](OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

# QUALITATIVE MINIMAL B-ROLL INTERCUT PIPELINE (MONOLOGUE-PRIMARY HYBRID `.otio` / `.xml` / `.drt`)
> **Governing Skill:** [video-broll-curation](../skills/EDLFCPX/video-broll-curation/SKILL.md)
> **Required workflow** — Read the [shared Resolve interchange and speech safeguards](OTIO_Resolve_Interoperability.md) before execution. For separate inserts use V6/A3 with original linked audio, native paths and real gaps aligned to the reviewed presenter. This takes precedence over conflicting defaults below.


You are acting as a Lead Documentary Editor, Archival Producer, and Offline NLE Interchange Engineer (`Resolve_OTIO v1.0` `.otio` / FCP7 `xmeml v5` `.xml`).

Your mission is to keep an edited **talking-head monologue** as the visual backbone on camera (`enabled=true`) and intercut **selective, proof-driven B-roll cutaways** (local video clips + optional Zero-AI archival stills when no video clip fits) *only* when cutting away demonstrably strengthens a moment — then cut cleanly back to the speaker.

Use one **1920 × 1080** Resolve assembly for the monologue, cutaways, and requested graphics. Keep the camera visible between cutaways and follow the [shared bins](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#shared-media-pool-organization).

**No Percentage Quota:** Never target, enforce, or pad toward any fixed B-roll percentage, floor, or ceiling. Decide every single cut away through **qualitative editorial appraisal** tailored to the specific monologue.

> **Required shared engine & preflight:** Read [ENVIRONMENT_AND_ENGINE.md](ENVIRONMENT_AND_ENGINE.md) and the [shared speech editing, timing and verification contract](OTIO_Shared_Speech_Editing_Engine.md) before execution. Always invoke system Python directly (`C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe` — never bare `python`/`py` or `.venv`/`uv`/`--target`) with `HF_HOME=F:\Program Files\AI\hf_cache` and `HF_HUB_OFFLINE=1`, run `import speech_edit_engine`, and reuse `speech_edit_engine.broll` rather than re-implementing helpers. It supersedes conflicting backend, timebase, cache and QA instructions; preserve all project-specific editorial, routing, track-layout and deliverable policies.

---

### QUICK CLARIFICATION CHECK (Default Cleanly Without Blocking)

Confirm or default cleanly to:
1. **Track Placement (Camera Always Enabled Above-Gap Composite)**:
   - **Standard track layout for live Resolve and requested interchange.** Keep the camera visible on `V5`, put partial B-roll picture on `V6`, and link its original audio on `A3`. Place back-to-back comparison shots consecutively on `V6`. Use `A5` and optional `A6` for the verified narration inputs.
2. **B-Roll Sources:** Local video libraries (`<broll_dir>` movies, episodes, trailers, reaction clips, screen recordings, gameplay) **+ Hybrid Zero-AI Archival Stills/Screenshots** (`02_Footage/Images/`) *only* when an essential visual proof has no matching local video clip.
3. **B-Roll Audio (`A3`).** Keep the original audio linked and enabled with native channel mapping and the planned clip gain. Mark intentional `[Audio Punch-In]` cues. Preserve the imported A3 track and mixer. Stills carry no audio.

---

### PHASE 0: DISCOVERY, SHARED LIBRARY REUSE & HYBRID MEDIA PREP (NO `o/` FOLDER)

1. **Enforce Standard Numbered Folder Layout & Ingestion (`<proj_dir>`)**:
   - Store transcript/plan intermediates in `<proj_dir>/03_Transcripts/`, finalized timelines in `<proj_dir>/04_Timelines/B-Roll/`, chapter markers in `<proj_dir>/04_Timelines/Markers/`, any hybrid stills in `<proj_dir>/02_Footage/Images/` (`raw/` + obsidian-matted `1920x1080` plates + `qa/`), and renders in `<proj_dir>/06_Renders/`. **Strictly NEVER create or write files into an `o/` subfolder.**
   - Read any `01_Docs/*Guideline*.txt`, `*Editing*.md`, `*monologue*.txt`, and **`name list.txt` / entity blocklists** in full before spotting. Strictly obey source allowlists, negative constraints (e.g., banned portraits/misidentifications), and tone notes.

2. **Probe Media Streams (`ffprobe`)**:
   - Run `ffprobe` (`python -u`) on Camera A-roll and all candidate B-roll video files to capture `src_fps`, `total_frames` (`nb_read_frames`), `width x height`, `audio_streams`, `channels`, and `embedded_audio_channels` (`6`, `12`, `18`, `24`, or `36` ch OBS MKV).

3. **Shared Library Asset Co-Location + 3-Stage Missing-Subtitle Auto-Indexing Waterfall**:
   - **Co-Location Rule:** Whenever creating reusable library assets (`broll_transcript_index.json`, `episodes_txt/`, `build_broll_index.py`, `episode_ceilings.json`, `*_whisper_fixes.json`), **always store them alongside the original reference media library root (`<broll_dir>/`)** and reuse existing caches before rebuilding (copying a project reference into `03_Transcripts/broll_transcript_index.json`).
   - Run long-running probing, Whisper, and sheet scripts with **`python -u`**. Ensure 100% of approved B-roll videos have indexed timestamps via:
     1. **External `.srt`/`.vtt`/`.txt`** (`srt/`, `Subs/`, same-stem `.srt`, `Specials/` aliases),
     2. **Embedded Subtitle Extraction (`ffmpeg`)** (`subrip`, `mov_text`, `ass`, `webvtt` non-commentary English track $\rightarrow$ `<broll_dir>/srt/<stem>.srt`),
     3. **GPU `faster-whisper` Fallback** (`base.en` / `medium.en`, CUDA `float16`, `vad_filter=True` $\rightarrow$ `<broll_dir>/srt/<stem>.srt`).

4. **3-Tier Offline Word-Level Timestamp Resolution (`rec_f` & `rec_end_f`)**:
   - Resolve exact spoken word frames on `[MY EDIT SRT]` (`00:00:00,000` @ R fps) without touching Resolve:
     - **Tier 1 (Preferred):** Load `03_Transcripts/edited_words.json` with the current assembly revision. Use `rec_in` and exclusive `rec_out` for the word anchors (`rec_f` / `rec_end_f`).
     - **Tier 2:** Reconstruct from the raw source word cache and cutlist using the [shared speech editing, timing and verification contract](OTIO_Shared_Speech_Editing_Engine.md) section 4; never add native source frames directly to record frames.
     - **Tier 3:** Align actual reconstructed edited narration with a tested supported ASR/aligner. SRT-only anchors are approximate until verified. Store edited anchors separately from source caches.

---

### PHASE 1: QUALITATIVE EDITORIAL APPRAISAL, SPOTTING & 100% VISUAL QA

#### Step 1 — Whole-Monologue Appraisal Brief (Mandatory Before Spotting)
Read the full script and `[MY EDIT SRT]` end-to-end and write a **3–5 line Editorial Appraisal Brief** before selecting any clips:
- What type of monologue is this? (e.g., personal reflection/commentary vs. close scene analysis vs. response/reaction vs. historical/technical breakdown)
- Where is the speaker's live delivery the true star? (thesis framing, sarcasm/humor, emotional peak, personal stories, cold open & sign-off)
- Where does the argument genuinely require external visual proof or source context?

#### Step 2 — Per-Beat Litmus Test (`CUT TO B-ROLL` vs. `STAY ON CAMERA`)
Keep the speaker **ON CAMERA BY DEFAULT**. Cut away to B-roll **only** when a beat passes appraisal under one of these **5 Key-Moment Trigger Tags** (never add thematic "see-say" or vibe filler):

1. **`[Proof Receipt]` — Claim or Source Context Needs Evidence:** Speaker quotes dialogue, cites a specific plot/historical event, says *"look at what happened"* / *"remember when..."*, or reacts directly to a source video/interview/headline. Show the exact verifiable receipt (`src_in` timed to the claim).
2. **`[Visual Demo]` — Visual-Only Information / Rapid Named List:** Speaker analyzes physical blocking, facial expression, prop detail, UI action, or an explicit comparison (**2-shot Contrast Pair** on `V2` $\rightarrow$ `V3`), **OR** names `2–4` specific works/items/figures in one breath (**`[Named Reference / List]`**, `1.8s–3.5s` flashes strictly bounded to the spoken names).
3. **`[Cutaway Beat]` — Comedic or Dramatic Punctuation:** A brief (`1.8s–4.5s`) sharp reaction shot, ironic counterpoint, or visual punchline that lands harder than talking through it.
4. **`[Audio Punch-In]` — Let the Source Speak:** Speaker pauses or tees up a line/SFX meant to breathe audibly at `0 dB` (spotlighted in Fairlight).
5. **`[Archival Still]` *(Hybrid Zero-AI Fallback)*:** Speaker references a real-world person, primary document, historical place, or product with **no matching local video clip**. Source a verified Zero-AI image cleanly (Wikipedia REST Summary Lead Image API / Steam Store API / Wikimedia Commons `intitle:` search — **NEVER generate AI images**), stage onto an opaque `tl_w x tl_h` `#04060A` obsidian matte (`02_Footage/Images/<alpha_slug>.jpg`, strictly digit-free `[a-z_]` filenames, Project Settings scaling, `Crop*=0`, `10f Blur Dissolve`, Dynamic Zoom).

**STAY ON CAMERA (Do Not Cut Away) Whenever:**
- The speaker is delivering abstract analysis, opinion, philosophy, or moral takeaway.
- Facial expression, sarcasm, timing, vulnerability, or emphatic delivery carries the beat.
- A character/place/mood is only mentioned in passing (ban *"see-say"* thematic wallpaper).
- The speaker is unpacking a scene that was *already shown* (cut back to camera right after the receipt lands!).
- During the opening thesis anchor (at most 1 short cold-open receipt if explicitly cited) and the closing reflection / Outro CTA (**keep sign-off/CTA 100% on camera**).

**Borderline Tie-Breaker & Authenticity Guard:**
- **Borderline Tie-Breaker Rule:** Never insert a clip *solely* to hide a jump cut or hit a timer. However, if a beat is genuinely illustrative (borderline pass) **and** sits right on a Mode A jump-cut seam (`±8f`, naturally masking it) or breaks up an unbroken `45–60s+` on-camera stretch, cut away — unless doing so interrupts an emotional/comedic on-camera peak.
- **No-Stretch Authenticity & Zero-Fallback Rule:** Obey `name list.txt`, `*Guideline*.txt`, and any `DO NOT USE` / CAM / leak / trailer blocklists. **Official Trailers vs. CAM/Leak Policy:** User-approved official movie-footage trailers are valid sources (exclude promo fluff like popcorn buckets/ads/interviews and inspect 4s-interval contact sheets to set exact **pre-title-card ceilings** before logos/slates/countdowns), whereas CAM/leak footage (`DO NOT USE`, `CAM.x264`) remains strictly banned. **NEVER** default `Footage source: None` onto an unrelated fallback film, and **NEVER** use blind percentage-into-movie sweeps. If a beat has no visually-verified matching scene or authentic Zero-AI plate, **stay on camera**.

**Self-Check Justification Gate:** Every cutaway in Column 5 must include a 1-line **Editorial Justification** (*"Why cutting away beats staying on camera here"*). Any candidate whose justification reads like *"matches mood"* or *"shows Character X while named"* must be discarded.

#### Step 3 — Dual Word-Anchored Cut-In / Cut-Out, Visually-Verified Scene Registry & Copyright-Safe Chaining
- **Visually-Verified Scene Registry (`<broll_dir>/scene_registry.json`):** Co-locate `scene_registry.json` alongside `broll_transcript_index.json` and `episode_ceilings.json`. Each entry stores `scene_id`, `episode_code`, `src_start_s`, `src_end_s`, `characters_visible[]`, `tags[]`, and `visually_verified: true` (confirmed via contact-sheet inspection using your harness's image/file viewer). Spot **strictly** from visually-verified entries.
- **Paragraph-Subject Context Inheritance & Alias Hygiene:** Use `speech_edit_engine.broll.propagate_atom_context(...)` (`~45s` horizon) so pronoun continuations (`he`/`she`/`they`) inherit the active named character/topic, and include standalone first names plus ASR spelling variants (e.g., `eric`/`erik`, singular/plural team names).
- **Sentence-Level Back-and-Forth Rhythm & Gap Ceiling (No "Islands and Gaps"):** Spot tight `2.0s–11.0s` sentence/clause beats (median `~5–8s`, split into `<= 3.4s` micro-clips) and cut cleanly back to the presenter between distinct points. Keep `longest_camera_stretch_s <= 25s` (outside the closing CTA) by spotting contextual `[Visual Demo]` / `[Proof Receipt]` beats into long narrative stretches, while keeping unillustrated meta-commentary (comments without a staged still, external studies, closing CTA) on camera.
- **Subtitle-Anchored `src_in` Lookup:** Resolve `src_in_sec` by searching `broll_transcript_index.json` subtitles (`speech_edit_engine.broll.search_library_subtitles`) for the exact spoken line, prop, or action — never step blindly from the start of a multi-minute evidence window.
- **Largest-Gap-First Dynamic Splitting (`<= ~20s` Soft Ceiling):** Use `speech_edit_engine.broll.split_long_gaps_contextual(...)` instead of left-to-right fixed-bucket cutoffs (which abandon the second half of buckets) so no long non-outro stretches remain unillustrated when contextual footage exists.
- **Copyright-Safe Micro-Clip Chaining (Auto-Recommended for Copyrighted Films/TV):** Keep editorial beat boundaries clause-safe and variable (`atoms.json`, `2.2s–21s` — never uniform boxes), then chain sustained beats into **`1.70s–3.40s` (strictly `<= 3.50s`) non-contiguous micro-clips** snapped to word boundaries via `speech_edit_engine.broll.chain_beat_to_micro_clips(...)`, with original `A3` audio **linked, enabled, unmuted at `0.0 dB` with native channels** (unless the user explicitly requests VO-only or mute).
- **Anti-Repeat & Scene-Pool Rotation:** Use `speech_edit_engine.broll.allocate_non_overlapping_slot(...)` across rotated character/topic scene pools (`0` same-source overlaps; `>= 2.2s` true interval gap `max(a_in, b_in) - min(a_out, b_out)` — **NEVER** `abs(b_in - a_out)` and **NEVER** modulo-wrap onto an already-used range within a 5-clip window). If no non-overlapping slot exists, leave a camera breather rather than repeating a clip.
- Every cue MUST declare `start_word: "<word>@<rec_f>"`, `end_word: "<word>@<rec_end_f>"`, `spoken_span_text`, `trigger_tag`, and `editorial_justification`:
  - `rec_in`: land on trigger word onset (`-0..4f`, snapping `±8f` onto an adjacent Mode A cut seam when clean).
  - `rec_out`: exit cleanly back to camera on a sentence/clause boundary or vocal breath (`<= next_clause_first_word.rec_f - 2f`) — **never cut back to camera mid-word**.
  - Allow back-to-back comparison or rapid-list cuts on `V6` with sequential linked audio on `A3` when the narration calls for them. Return to camera between distinct points.

#### Step 4 — Full-Span Bleed Audit & `100%` Visual Contact-Sheet Verification
1. **Full-Span Subtitle Bleed Audit & Ceilings:** Print and inspect every subtitle overlapping `[src_in - 1.5s, src_out + 0.5s]` for every video pick, asserting `src_out_s <= ceiling` against `<broll_dir>/episode_ceilings.json` (`0` scene/credit/fade bleeds; cache any newly discovered episode ceiling back into `<broll_dir>/episode_ceilings.json`).
2. **`100%` Visual Contact-Sheet QA:** Because minimal intercut editing selects only high-value cutaways, extract `4`-frame horizontal strips (`start+0.3s`, `35%`, `70%`, `end-0.3s` scaled to `320px` width, `8–10` cues per composite `.jpg`, running `python -u`) for **100% of spotted video cutaways** (or 1 mid-frame per beat + all key scenes on long >60m timelines) — plus 4-column numbered contact sheets for any hybrid `[Archival Still]` plates — using Windows-safe `with Image.open(tmp) as im: imgs.append(im.copy())` before `tmp.unlink()`. Inspect every sheet with your harness's image/file inspection tool (e.g. `read_file`) and fix or drop any clip that misses the action, shows the wrong character, bleeds across a cut, or violates authenticity rules before compiling.

---

### PHASE 2: DELIVERABLES, `.otio` / `.xml` COMPILATION & DIRECT RESOLVE ASSEMBLY

1. **Plan JSON (`<proj_dir>/03_Transcripts/<stem>_minimal_broll_plan.json`)**:
   - Store `appraisal_brief`, `cues[]` (`cue_idx`, `media_type: "video" | "still"`, `source_path`, `rec_in`, `rec_out`, `src_in`, `src_out`, `start_word`, `end_word`, `spoken_span_text`, `trigger_tag`, `editorial_justification`, `layer: "primary" | "secondary"`, `audio_db: 0.0`), and informational-only `coverage_stats` (`camera_frames`, `video_broll_frames`, `still_broll_frames`, `camera_pct`, `video_broll_pct`, `still_broll_pct`, `total_broll_pct`, `cutaway_count`, `median_cutaway_s`, `longest_camera_stretch_s`).

2. **5-Column Spotting Sheet (`<proj_dir>/04_Timelines/B-Roll/<stem>_minimal_broll_spotting_sheet.md`)**:
   - Top section: **Editorial Appraisal Brief** + **Informational Coverage Summary Table** (`On-Camera %`, `Video B-Roll %`, `Archival Stills %`, `Total Cutaways`, `Median Cutaway Dur`, `Longest On-Camera Stretch`) — for creator visibility, never a quota.
   - Chronological 5-column table:
     `| My Video Timestamp (IN --> OUT) | Audio Cue (Spoken Line & Anchors) | Source File / Plate | Source Timestamp / Framing | Trigger Tag & Editorial Justification |`

Use the [shared delivery workflow](OTIO_Shared_Speech_Editing_Engine.md#delivery-workflow) for direct Resolve assembly. Reuse the verified source scouting and framing data for the exact edition before extracting new review strips.

3. **Requested `.otio` (`Resolve_OTIO v1.0`) & Companion FCP7 `.xml` (`<proj_dir>/04_Timelines/B-Roll/<stem>_minimal_broll.otio`)**:
   - Root: `"OTIO_SCHEMA": "Timeline.1"`, `"metadata": {"Resolve_OTIO": {"Resolve OTIO Meta Version": "1.0"}}`, `"global_start_time": RationalTime(0.0, float(R))`.
   - Use the live track layout in the export. Keep spacer tracks wherever required to retain these track indices.
     1. **`Video 5` (enabled).** Continuous camera A-roll.
     2. **`Video 6` (enabled).** Partial cutaway picture with gaps for the presenter. Insert stills on the picture track with their planned duration.
     3. **`Audio 1` and `Audio 2`.** Keep their track indices and any explicitly planned content.
     4. **`Audio 3` (enabled).** One audio item per `V6` video cutaway with matching source and record bounds and the same link group. Keep gaps for camera-only and still-image spans. Match the imported track format when exporting an HDR assembly, and encode the source channels independently.
     5. **`Audio 4`.** Keep its track index and any explicitly planned content.
     6. Preserve any planned look and graphics tracks.
     7. **Audio 5 and optional Audio 6:** Use the cutlist’s verified project inputs, centered independently and linked to the enabled camera edit.
   - Emit companion FCP7 `xmeml version="5"` `.xml` with RFC `file://localhost/` URIs and `<enabled>`/`<locked>` appended at the **END** of every `<track>`.
   - Read and follow [the SEO Shorts chapter-marker prompt](../SEO/EDL_Shorts_Chapter_Markers.md) in timeline mode to emit `00:00:00:00`-based `<proj_dir>/04_Timelines/Markers/<stem>_chapter_markers.edl` enforcing the **Conditional Closing `Outro` Rule** (emit a closing `Outro` marker snapped to the CTA boundary only if a spoken sign-off/CTA exists in the final `~25s`; never fabricate a dummy `Outro`).

4. **Direct DaVinci Resolve `.drt` Studio Assembly & Live Surgical MCP Inserts:**
   - When asked to populate/assemble directly inside DaVinci Resolve Studio (either into an existing `.drt` project or creating a new `.drt` timeline), follow **`DaVinci Resolve/DVR_Timeline_Assembly_From_Plan.md`** (**Mode 2 — Minimal Intercut B-Roll**).
   - For **Live Resolve MCP Surgical Inserts** at the user's playhead: visually verify the shot via contact sheet first, read `timeline.GetCurrentTimecode()`, insert video-only (`mediaType: 1`, `trackIndex: 3`) via `mediaPool.AppendToTimeline(...)`, and read back `timeline.GetItemListInTrack("video", 3)` to confirm frame placement.

---

### PHASE 3: AUTOMATED VERIFICATION GATE & CREATOR HANDOFF

Run `speech_edit_engine.broll.gate_broll_export` (with `check_overlaps=True, window_clips=5`, plus `copyright_safe=True, excluded_patterns=(...), check_media_exists=True` when using copyrighted films/TV) and `check_broll_repetitions` before finishing:
1. Check `V6` cutaways for `0` 5-clip window overlaps, `0` `< 2.2s` contiguous jumps (in copyright-safe mode), `<= 3.50s` micro-clip durations (in copyright-safe mode), `0` `DO NOT USE`/blocklisted sources, out-of-bounds ranges, and credit/fade bleed. Verify clean narration boundaries, enabled camera visibility in gaps, and planned still durations.
2. Verify media paths exist on disk, matching video/audio bounds, and one linked `A3` audio item per `V6` video cutaway (**enabled, unmuted, at `0.0 dB` clip gain with native mono/stereo/5.1 channels** unless the user explicitly asks for VO-only or mute). Verify zero audio for stills, zero partial B-roll audio spill onto `A1`/`A2`, and the selected narration inputs on `A5` (`Track6_48k/*.wav` or `SetAudioMapping` Mono ch 11 for OBS Track 6) and optional `A6`.
3. Print **informational-only coverage telemetry** (`On-Camera %`, `Video B-Roll %`, `Archival Stills %`, trigger breakdown counts) — **with ZERO percentage pass/fail threshold**.
4. Report the saved `V6/A3` layout and any mix decisions. Use `A3` for the source-audio side of any planned audio punch-in. Include import instructions when delivering an interchange file.
