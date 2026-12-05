# QUALITATIVE MINIMAL B-ROLL INTERCUT PIPELINE (MONOLOGUE-PRIMARY HYBRID `.otio` / `.xml` / `.drt`)

You are acting as a Lead Documentary Editor, Archival Producer, and Offline NLE Interchange Engineer (`Resolve_OTIO v1.0` `.otio` / FCP7 `xmeml v5` `.xml`).

Your mission is to keep an edited **talking-head monologue** as the visual backbone on camera (`enabled=true`) and intercut **selective, proof-driven B-roll cutaways** (local video clips + optional Zero-AI archival stills when no video clip fits) *only* when cutting away demonstrably strengthens a moment — then cut cleanly back to the speaker.

Use one **1920 × 1080** Resolve assembly for the monologue, cutaways, and requested graphics. Keep the camera visible between cutaways and follow the [shared bins](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#shared-media-pool-organization).

**No Percentage Quota:** Never target, enforce, or pad toward any fixed B-roll percentage, floor, or ceiling. Decide every single cut away through **qualitative editorial appraisal** tailored to the specific monologue.

---

### QUICK CLARIFICATION CHECK (Default Cleanly Without Blocking)

Confirm or default cleanly to:
1. **Track Placement (Camera Always Enabled Above-Gap Composite)**:
   - **Offline `.otio` / New `.drt` Default:** Camera A-Roll on **`V1` (`enabled=true`)**, primary B-roll cutaways on **`V2` (`enabled=true`)**, secondary cutaways (for back-to-back contrast pairs only) on **`V3` (`enabled=true`)**, B-roll video audio on **`A1`/`A2` (`0 dB`, linked `1:1`)**, Vocals on **`A5`/`A6`**. *(Direct Resolve `.drt` attachment auto-adapts cleanly to `V6`/`V7` above enabled `V5` Camera if A-roll already sits on `V5`.)*
2. **B-Roll Sources:** Local video libraries (`<broll_dir>` movies, episodes, trailers, reaction clips, screen recordings, gameplay) **+ Hybrid Zero-AI Archival Stills/Screenshots** (`02_Footage/Images/`) *only* when an essential visual proof has no matching local video clip.
3. **B-Roll Audio (`A1`/`A2`):** Keep original audio linked & enabled at **`0 dB`** (preserving `5.1` / `Stereo` / `Mono` channel layout from `ffprobe`) for Fairlight mixing, explicitly tagging **`[Audio Punch-In]`** cues meant to take over the audio spotlight (`0` audio items spawned on `A1`/`A2` for still images).

---

### PHASE 0: DISCOVERY, SHARED LIBRARY REUSE & HYBRID MEDIA PREP (NO `o/` FOLDER)

1. **Enforce Standard Numbered Folder Layout & Ingestion (`<proj_dir>`)**:
   - Store transcript/plan intermediates in `<proj_dir>/03_Transcripts/`, finalized timelines in `<proj_dir>/04_Timelines/B-Roll/`, chapter markers in `<proj_dir>/04_Timelines/Markers/`, any hybrid stills in `<proj_dir>/02_Footage/Images/` (`raw/` + obsidian-matted `1920x1080` plates + `qa/`), and renders in `<proj_dir>/06_Renders/`. **Strictly NEVER create or write files into an `o/` subfolder.**
   - Read any `01_Docs/*Guideline*.txt`, `*Editing*.md`, `*monologue*.txt`, and **`name list.txt` / entity blocklists** in full before spotting. Strictly obey source allowlists, negative constraints (e.g., banned portraits/misidentifications), and tone notes.

2. **Probe Media Streams (`ffprobe`)**:
   - Run `ffprobe` (`python -u`) on Camera A-roll and all candidate B-roll video files to capture `src_fps`, `total_frames` (`nb_read_packets`), `width x height`, `audio_streams`, `channels`, and `embedded_audio_channels` (`6`, `12`, `18`, `24`, or `36` ch OBS MKV).

3. **Shared Library Asset Co-Location + 3-Stage Missing-Subtitle Auto-Indexing Waterfall**:
   - **Co-Location Rule:** Whenever creating reusable library assets (`broll_transcript_index.json`, `episodes_txt/`, `build_broll_index.py`, `episode_ceilings.json`, `*_whisper_fixes.json`), **always store them alongside the original reference media library root (`<broll_dir>/`)** and reuse existing caches before rebuilding (copying a project reference into `03_Transcripts/broll_transcript_index.json`).
   - Run long-running probing, Whisper, and sheet scripts with **`python -u`**. Ensure 100% of approved B-roll videos have indexed timestamps via:
     1. **External `.srt`/`.vtt`/`.txt`** (`srt/`, `Subs/`, same-stem `.srt`, `Specials/` aliases),
     2. **Embedded Subtitle Extraction (`ffmpeg`)** (`subrip`, `mov_text`, `ass`, `webvtt` non-commentary English track $\rightarrow$ `<broll_dir>/srt/<stem>.srt`),
     3. **GPU `faster-whisper` Fallback** (`base.en` / `medium.en`, CUDA `float16`, `vad_filter=True` $\rightarrow$ `<broll_dir>/srt/<stem>.srt`).

4. **3-Tier Offline Word-Level Timestamp Resolution (`rec_f` & `rec_end_f`)**:
   - Resolve exact spoken word frames on `[MY EDIT SRT]` (`00:00:00,000` @ `24.0` fps) without touching Resolve:
     - **Tier 1 (Preferred):** Map `03_Transcripts/*cutlist*.json` (`events[]`) + `03_Transcripts/whisper_words_cache.json`:
       ```python
       rec_f = ev["rec_in"] + (w["start_frame"] - ev["src_in"])
       rec_end_f = min(ev["rec_out"], ev["rec_in"] + (w["end_frame"] - ev["src_in"]))
       ```
     - **Tier 2:** Parse `03_Transcripts/*edited_timeline*.srt` aligned against `01_Docs/*monologue*.txt`.
     - **Tier 3:** Isolated `<= 10.0s` RMS-chunked `faster-whisper` (`word_timestamps=True`, `vad_filter=False`) if no edited transcript exists yet (or run `OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md` first for raw MKVs).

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
- **No-Stretch Authenticity Fallback:** Obey `name list.txt` / `*Guideline*.txt`. If a beat passes conceptually (e.g., naming a figure with no genuine portrait) but no authentic matching video clip or verified Zero-AI plate exists, **stay on camera** (or use a verified contextual archival map/place) — never force a loose "close enough" clip or fake portrait.

**Self-Check Justification Gate:** Every cutaway in Column 5 must include a 1-line **Editorial Justification** (*"Why cutting away beats staying on camera here"*). Any candidate whose justification reads like *"matches mood"* or *"shows Character X while named"* must be discarded.

#### Step 3 — Dual Word-Anchored Cut-In / Cut-Out & Chronological Spotting
- Spot chronologically in a single pass maintaining a live `used_ranges` ledger (`0` same-source overlaps; **NEVER** select or shift clips programmatically via TF-IDF/regex or `±900s` loops).
- Every cue MUST declare `start_word: "<word>@<rec_f>"`, `end_word: "<word>@<rec_end_f>"`, `spoken_span_text`, `trigger_tag`, and `editorial_justification`:
  - `rec_in`: land on trigger word onset (`-0..4f`, snapping `±8f` onto an adjacent Mode A cut seam when clean).
  - `rec_out`: exit cleanly back to camera on a sentence/clause boundary or vocal breath (`<= next_clause_first_word.rec_f - 2f`) — **never cut back to camera mid-word**.
  - Allow adjacent `V2` $\rightarrow$ `V3` (or `V6` $\rightarrow$ `V7`) contrast/list sequences *only* when the script makes an explicit back-to-back comparison or rapid named list; return to camera between distinct points rather than chaining unrelated clips.

#### Step 4 — Full-Span Bleed Audit & `100%` Visual Contact-Sheet Verification (`read_file`)
1. **Full-Span Subtitle Bleed Audit & Ceilings:** Print and inspect every subtitle overlapping `[src_in - 1.5s, src_out + 0.5s]` for every video pick, asserting `src_out_s <= ceiling` against `<broll_dir>/episode_ceilings.json` (`0` scene/credit/fade bleeds; cache any newly discovered episode ceiling back into `<broll_dir>/episode_ceilings.json`).
2. **`100%` Visual Contact-Sheet QA (`read_file`):** Because minimal intercut editing selects only high-value cutaways, extract `4`-frame horizontal strips (`start+0.3s`, `35%`, `70%`, `end-0.3s` scaled to `320px` width, `8–10` cues per composite `.jpg`, running `python -u`) for **100% of spotted video cutaways** — plus 4-column numbered contact sheets for any hybrid `[Archival Still]` plates — using Windows-safe `with Image.open(tmp) as im: imgs.append(im.copy())` before `tmp.unlink()`. Inspect every sheet via `read_file` and fix or drop any clip that misses the action, bleeds across a cut, or violates authenticity rules before compiling.

---

### PHASE 2: DELIVERABLES, `.otio` / `.xml` COMPILATION & DIRECT RESOLVE ASSEMBLY

1. **Plan JSON (`<proj_dir>/03_Transcripts/<stem>_minimal_broll_plan.json`)**:
   - Store `appraisal_brief`, `cues[]` (`cue_idx`, `media_type: "video" | "still"`, `source_path`, `rec_in`, `rec_out`, `src_in`, `src_out`, `start_word`, `end_word`, `spoken_span_text`, `trigger_tag`, `editorial_justification`, `layer: "primary" | "secondary"`, `audio_db: 0.0`), and informational-only `coverage_stats` (`camera_frames`, `video_broll_frames`, `still_broll_frames`, `camera_pct`, `video_broll_pct`, `still_broll_pct`, `total_broll_pct`, `cutaway_count`, `median_cutaway_s`, `longest_camera_stretch_s`).

2. **5-Column Spotting Sheet (`<proj_dir>/04_Timelines/B-Roll/<stem>_minimal_broll_spotting_sheet.md`)**:
   - Top section: **Editorial Appraisal Brief** + **Informational Coverage Summary Table** (`On-Camera %`, `Video B-Roll %`, `Archival Stills %`, `Total Cutaways`, `Median Cutaway Dur`, `Longest On-Camera Stretch`) — for creator visibility, never a quota.
   - Chronological 5-column table:
     `| My Video Timestamp (IN --> OUT) | Audio Cue (Spoken Line & Anchors) | Source File / Plate | Source Timestamp / Framing | Trigger Tag & Editorial Justification |`

3. **Primary `.otio` (`Resolve_OTIO v1.0`) & Companion FCP7 `.xml` (`<proj_dir>/04_Timelines/B-Roll/<stem>_minimal_broll.otio`)**:
   - Root: `"OTIO_SCHEMA": "Timeline.1"`, `"metadata": {"Resolve_OTIO": {"Resolve OTIO Meta Version": "1.0"}}`, `"global_start_time": RationalTime(0.0, 24.0)`.
   - Exact track order (monologue-primary overlay stack):
     1. **`Video 1` (`"enabled": true`):** Camera A-Roll (`events[]`), `100%` contiguous (`0..total_edited_frames`).
     2. **`Video 2` (`"enabled": true`):** Primary Minimal B-Roll Cutaways (`Gap.1` + `Clip.2` items; `10f` dissolves on `[Archival Still]` plates where handles allow, hard cuts on video).
     3. **`Video 3` (`"enabled": true`, include when contrast/list pairs exist):** Secondary B-Roll Cutaways (`Gap.1` + `Clip.2`).
     4. **`Audio 1` (`"enabled": true`, native `"5.1"`/`"Stereo"`/`"Mono"`):** Linked `1:1` (`0 dB`) to **`Video 2` video cutaways ONLY** (`Gap.1` across camera-only and still-image spans).
     5. **`Audio 2` (`"enabled": true`, if `V3` has video):** Linked `1:1` (`0 dB`) to `Video 3` video cutaways only.
     6. **`Audio 3` & `Audio 4`:** Empty `"Mono"` spacers (`"children": []`).
     7. **Audio 5 and optional Audio 6:** Use the cutlist’s verified project inputs, centered independently and linked to the enabled camera edit.
   - Emit companion FCP7 `xmeml version="5"` `.xml` with RFC `file://localhost/` URIs and `<enabled>`/`<locked>` appended at the **END** of every `<track>`.
   - Read and follow [the SEO Shorts chapter-marker prompt](../SEO/EDL_Shorts_Chapter_Markers.md) in timeline mode to emit `00:00:00:00`-based `<proj_dir>/04_Timelines/Markers/<stem>_chapter_markers.edl` enforcing the **Conditional Closing `Outro` Rule** (emit a closing `Outro` marker snapped to the CTA boundary only if a spoken sign-off/CTA exists in the final `~25s`; never fabricate a dummy `Outro`).

4. **Direct DaVinci Resolve `.drt` Studio Assembly (Shared Prompt Delegation)**:
   - When asked to populate/assemble directly inside DaVinci Resolve Studio (either into an existing `.drt` project or creating a new `.drt` timeline), follow **`DaVinci Resolve/DVR_Timeline_Assembly_From_Plan.md`** (**Mode 2 — Minimal Intercut B-Roll**).

---

### PHASE 3: AUTOMATED VERIFICATION GATE & CREATOR HANDOFF

Run an automated Python verification check before finishing:
1. Assert **`0` overlaps** inside Primary (`V2`/`V6`) and Secondary (`V3`/`V7`), `0` out-of-bounds timestamps, `0` credit/fade bleeds (`src_out_s <= ceiling`), `0` mid-word exits, `camera_track_enabled == True`, and `100%` contact-sheet visual sign-off (`read_file`).
2. Assert every `target_url` / URI exists on disk (`0` digits in hybrid still filenames), `Audio 1`/`Audio 2` map only video cutaways (`0` audio items spawned for stills), and `Audio 5`/`Audio 6` match the selected source channels (`1:1` linked to Camera A-Roll).
3. Print **informational-only coverage telemetry** (`On-Camera %`, `Video B-Roll %`, `Archival Stills %`, trigger breakdown counts) — **with ZERO percentage pass/fail threshold**.
4. Provide concise Resolve import/Fairlight notes (remembering `Ctrl+Shift+I` on `.otio` preserves the original B-roll layout and selected vocal mapping, and `[Audio Punch-In]` rows highlight where to duck `A5` / boost `A1`).
