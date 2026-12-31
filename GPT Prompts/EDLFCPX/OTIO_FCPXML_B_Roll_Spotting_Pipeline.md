> **Before execution, read the [shared frame-rate contract](OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

> **Governing Skill:** [video-broll-curation](../skills/EDLFCPX/video-broll-curation/SKILL.md)
> **Required workflow** — Read the [shared Resolve interchange and speech safeguards](OTIO_Resolve_Interoperability.md) before execution. When cue-based coverage is selected, follow the insert workflow on V6/A3. The full checkerboard defaults, continuous fill and combined master instructions below apply only to full coverage. This takes precedence over conflicting defaults below.

You are acting as an elite Video Editor, Archival Producer, and Offline NLE Interchange Engineer (`Resolve_OTIO v1.0` `.otio` / FCP7 `xmeml v5` `.xml`).

I have an edited talking-head / video-essay assembly in a project folder (`<proj_dir>` — typically an existing cutlist JSON, `[MY EDIT SRT]` `*_edited_timeline.srt`, `.edl`/`.xml`, or raw recording + monologue script) **AND** a local B-roll media library (`<broll_dir>` containing episodic/movie `.mp4`/`.mkv` video files paired with `.srt` subtitles or timestamped `.txt` transcripts).

**Nothing needs to be modified inside DaVinci Resolve.** Your mission is to spot the entire timeline offline, validate every timestamp and stream layout programmatically via Python + `ffprobe`, and compile a standalone one-click **`Resolve_OTIO v1.0` `.otio`** master timeline (plus a companion FCP7 `.xml` and 5-column Markdown spotting sheet) so I can import the complete multi-track edit into DaVinci Resolve in one step.

> **Required shared engine & preflight:** Read [ENVIRONMENT_AND_ENGINE.md](ENVIRONMENT_AND_ENGINE.md) and the [shared speech editing, timing and verification contract](OTIO_Shared_Speech_Editing_Engine.md) before execution. Always invoke system Python directly (`C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe` — never bare `python`/`py`, `.venv`, `conda`, `uv`, or `--target`) with `HF_HOME=F:\Program Files\AI\hf_cache` and `HF_HUB_OFFLINE=1`, and reuse `speech_edit_engine`. It supersedes conflicting backend, timebase, cache and QA instructions; preserve all project-specific editorial, routing, track-layout and deliverable policies.

---

### QUICK CLARIFICATION CHECK (Ask Before Compiling Only If Ambiguous)

Confirm or default cleanly to:
1. **Track layout.** Alternate source footage on V1/A1 and V2/A2 for the full edit. Keep slides on V3 and camera on V5. The standalone OTIO uses checkerboard playback visibility for V5. Both live Resolve timelines receive the full checkerboard and inherit track states and mixer settings from the imported HDR template.
2. **B-Roll Audio (`A1`/`A2`)**: Preserve **original channel layout (`5.1` `[1..6]`, `Stereo` `[1..2]`, or `Mono` `[1]`)** at `0 dB` (unmuted) for Fairlight mixing / punch-ins (or mute if explicitly requested).
3. **Talking-head audio routing.** Use the [verified project audio routing](OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md#phase-1-constant-gain-extraction-rms-chunking--whisper-cache) from the cutlist. Center A5 and optional A6 independently.
4. **Coverage Density**: `100%` continuous checkerboard B-roll from frame `0` to `total_edited_frames` (`0` black frames).

---

### PHASE 0: INPUT & MEDIA LIBRARY PROBE (`ffprobe`, NUMBERED FOLDER LAYOUT, NO `o/` FOLDER)

1. **Locate Existing Assembly Inputs & Editing Guidelines (`<proj_dir>`)**:
   - **Standard Numbered Layout:** Store intermediate manifests in `<proj_dir>/03_Transcripts/` and finalized B-roll timeline deliverables in `<proj_dir>/04_Timelines/B-Roll/` (raw media lives strictly in `<proj_dir>/02_Footage/Camera/` & `02_Footage/B-Roll/` or external `<broll_dir>`). **Never create or write files into an `o/` subfolder.**
   - **Mandatory `01_Docs/*Guideline*.txt` Discovery**: Scan `<proj_dir>/01_Docs/` (and `<proj_dir>/`) for any `*Guideline*.txt`, `*Editing*.md`, or `*Notes*.txt` file and read it in full. Enforce its **approved film/season allowlist** (never pull clips from unapproved films/seasons), **Sequence map (`Seq A..K`)**, explicit scene callouts, and sequence-specific pacing rules (e.g., restrained scene holds vs. brisk montages).
   - Inspect `<proj_dir>/03_Transcripts/` (falling back cleanly to `<proj_dir>/v/` or `<proj_dir>/` for legacy projects) for `[MY EDIT SRT]` (`*edited_timeline*.srt`), existing cutlist JSON (`*cutlist*.json` or `whisper_words_cache.json`), and check `<proj_dir>/04_Timelines/Assembly/` for `.otio`/`.xml`/`.edl` events (`rec_in`, `rec_out`, `src_in`, `src_out`, `dur`).
   - If no edited cutlist/`[MY EDIT SRT]` exists yet, first transcribe/prune dead air & false starts against `01_Docs/*monologue*.txt` using the companion monologue pipeline (`OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md`) to lock down exact `events[]` and `03_Transcripts/<stem>_edited_timeline.srt`.

2. **Probe Camera & B-Roll Video/Audio/Subtitle Streams (`ffprobe`)**:
   - Never assume frame rates, stream counts, or audio channel layouts. Run `ffprobe` on every approved B-roll source file and on the camera A-roll file:
     ```bash
     ffprobe -v error -show_entries stream=index,codec_type,codec_name,channels,r_frame_rate,nb_read_frames,width,height:stream_tags=language,title -count_frames -show_entries format=duration "<media_file>"
     ```
   - Record per file:
     - `src_fps`: e.g. `24.0` (`24/1`) vs `24000/1001` (`23.976`).
     - `total_frames` (`nb_read_frames`, or fallback `round(duration * src_fps)`).
     - `audio_streams` & `embedded_audio_channels`: record both stream 0's `channels` (`6` $\rightarrow$ `5.1`, `2` $\rightarrow$ `Stereo`, `1` $\rightarrow$ `Mono`) AND total flattened channels across all audio streams (e.g., `24` on a 4×6ch Blu-ray `.mp4`, or `36` on a 6×6ch OBS `.mkv` where Track 5 = stream `4` / Ch `25`, Track 6 = stream `5` / Ch `31`).

3. **Co-Locate & Reuse Shared Series B-Roll Caches + 3-Stage Auto-Indexing Waterfall (`<broll_dir>/broll_transcript_index.json`)**:
   - **Shared Library Asset Co-Location & Reuse Rule**: Whenever creating reusable cross-project reference/library assets (`broll_transcript_index.json`, `episodes_txt/`, `build_broll_index.py`, `episode_ceilings.json`, `*_whisper_fixes.json`), **always place them alongside the original reference media library root (`<broll_dir>/`)** (e.g., `E:\Movies\Hellaverse\Helluva Boss\`) rather than burying them only inside ephemeral project/scratch directories. Before probing/indexing `<broll_dir>`, check `<broll_dir>/` for an existing `broll_transcript_index.json` and `episodes_txt/` and reuse them directly whenever episode counts match (or run `python -u <broll_dir>/build_broll_index.py` when new episodes arrive), saving/copying a project reference into `03_Transcripts/broll_transcript_index.json`. Run long-running probing/Whisper/sheet scripts with `python -u` (unbuffered stdout).
   - Otherwise ensure **100% of approved B-roll video files** have a timestamped English `.srt` indexed (`episode_code -> {filename, path, dur_ms, total_frames, src_fps, channels, embedded_audio_channels, subtitles: [{start_tc, end_tc, start_ms, end_ms, text}]}`) via this exact 3-stage waterfall (applying any `<broll_dir>/*_whisper_fixes.json` normalization map if present):
     1. **Stage 1 — External `.srt`/`.vtt`/`.txt`**: Match existing English sidecar subtitles (`srt/`, `srt/English/* - English.srt`, `srt/eng/* - eng.srt`, `Subs/`, same-stem `.srt`, and `Specials/` aliases such as `S01E08` $\rightarrow$ `S00E03`).
     2. **Stage 2 — Embedded Subtitle Stream Extraction (`ffmpeg`)**: If a video lacks an external `.srt`, check its probed `codec_type == "subtitle"` streams for an English text-based track (`subrip`, `mov_text`, `ass`, `webvtt` — preferring full dialogue over `forced`/`commentary`/`SDH` if multiple exist) and extract it to `<broll_dir>/srt/<stem>.srt`:
        ```bash
        ffmpeg -y -i "<video_file>" -map 0:<sub_stream_idx> "<broll_dir>/srt/<stem>.srt"
        ```
     3. **Stage 3 — GPU `faster-whisper` Fallback**: Only if neither external nor text-based embedded subtitles exist (e.g., bitmap `hdmv_pgs_subtitle`/`dvd_subtitle` or raw unsubtitled clip), transcribe its primary audio stream (`0:a:0`) with `faster-whisper` (`base.en` or `medium.en` on CUDA `float16`, `vad_filter=True` to skip pure music/ambience) and cache `<broll_dir>/srt/<stem>.srt` for permanent reuse.
   - Strip display tags (`<i>`, `{\an8}`, etc.) when indexing text, while preserving exact `start_tc`, `start_ms`, and `end_ms`.

---

### PHASE 1: NARRATIVE-DRIVEN VARIABLE-DURATION 2-TIER B-ROLL SPOTTING & ANTI-HALLUCINATION VERIFICATION

### Cue list and source scouting

Use the project's edit cue list as the shot brief. Match each excerpt to its spoken beat, scene intent and exact approved source edition. Confirm that the selected movie or episode actually contains the scene and inspect the shot across the proposed source range. For an unavailable scene, follow the cue's approved fallback on V3. In full-checkerboard mode, place relevant approved source footage underneath on V1/V2 and label it as illustrative in the spotting sheet. Check full coverage with V3 hidden.

Build/reuse source-identified PySceneDetect shot boundaries and representative frames as retrieval assistance; verify chosen spans visually. Use current `edited_words.json` for narration anchors, with the shared timing contract for legacy reconstruction. Look up the exact edition’s existing contact sheets, subtitles, scene boundaries, verified reusable excerpts, and framing or letterbox measurements before generating new material. Save newly verified reusable source ranges beside the matching edition with the source identity, in/out and a short scene description. Save reusable sheets as `<source stem> - Scouting Contact Sheet.jpg` beside the matching movie or episode, with readable source timecodes. Save mixed-source edit verification sheets and cut-specific checks in the project’s `.work/` folder.

Before choosing clip framing, look beside the source video for `<source stem> - Framing.json`. Save reusable findings there with the source filename, size and modification time, encoded dimensions, sample aspect ratio, baked-in bar status, and the source ranges and timecodes checked. Inspect the source pixels to distinguish encoded bars from bars added by the Resolve viewer or project scaling. Record “no baked-in bars observed” only for the sampled footage. If the file has changed or the planned excerpt lies outside checked ranges, sample that excerpt and update the sidecar. When a Transform Zoom has been validated, record both zoom axes and the tested timeline dimensions and input scaling.

Generate the editorial B-roll plan (`03_Transcripts/broll_plan.json`) and 5-column Markdown spotting sheet (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll_spotting_sheet.md`) following the **`v7` Clause-Safe, Bleed-Verified Spotting Rules**:

1. **Clause-Safe Atomization, Breath-Pause Snapping & Pacing Tiers (`2.0s–22.0s`, NO Uniform `~8s` Boxes)**:
   - Cover **every single frame** of `[MY EDIT SRT]` (`0` $\rightarrow$ `total_edited_frames`) with zero skipped sections or gaps (`broll[i].rec_out == broll[i+1].rec_in`).
   - **NEVER pre-slice into uniform `~7–9s` boxes AND NEVER cut mid-noun-phrase** just because an `.srt` subtitle wrapped onto a new line.
   - Build **clause-safe timing atoms (`atoms.json`)** from word-level timestamps in `cutlist.json` / `[MY EDIT SRT]`:
     - Split strictly on **sentence endings (`.`, `?`, `!`)**, **explicit named-title list items** (so rapid film/episode callouts can cut per title), **major clause conjunctions (`, but`, `, because`, `, while`, `, except`, `;`, `—`) where both sides are `>= 2.2s`**, AND a **forced hard CTA / Outro atom boundary** right before any closing spoken sign-off/CTA in the final `~25s` (e.g., *"thanks for watching"*, *"that's it for today"*, *"make sure to subscribe"*, *"see you in the next video"*, *"let me know in the comments"*, or spoken audio continuing past the final sentence of `* - monologue.txt`) even if Whisper omitted punctuation, giving the outro its own clean cut boundary for chapter/marker snapping.
     - Snap every atom boundary to exact Mode A `events[]` cut frames when within `±8 frames`, and onto the midpoint of the local vocal pause inside continuous Mode A clips so visual cuts always land on natural speaker breaths.
     - Annotate each atom with `monologue_paragraph`, `guideline_seq` (`Seq A..K` from `*Guideline*.txt` if present), and `pacing_mode`.
   - **Editorial Pacing Tiers (Determined Per Cue by Discourse + `Editing Guideline`)**:
     - **Brisk Receipt / Named-Title Montage (`2.0s–5.5s`):** Fast punchlines, sharp reactions, or multi-work list callouts (*"`Good Time`, `The Lighthouse`, and `The Batman`"* $\rightarrow$ cut one matching shot per spoken title at its exact word onset!).
     - **Standard Analytical Flow (`5.5s–11.5s`, target median `6.5s–10.5s`):** Complete `1–2` sentence essay points—do **not** let ordinary analytical commentary drift past `12s`.
     - **Deliberate Sustained Scene Hold (`12.0s–22.0s`, hard cap `<= 22.0s` unless `*Guideline*.txt` explicitly requests longer):** Reserved **strictly** for continuous onscreen dramatic exchanges or restrained emotional scenes analyzed step-by-step in the script/guideline.
   - Alternate every finalized cue sequentially between **Odd (`V1/A1`)** and **Even (`V2/A2`)** tracks (`track_pair = 1 if clip_idx % 2 == 1 else 2`).

2. **Chronological LLM-First 2-Tier Spotting & Full-Span Bleed Prevention**:
   - **NEVER select or score B-roll scenes programmatically** (no keyword/TF-IDF/regex matching, no blind `±900s` overlap-shifting loops, and no fallback filler clips).
   - **Single-Threaded Chronological Default (`<= 25 min` Timelines)**: For timelines `<= 25 min`, spot chronologically from `atom 1..K` in a **single pass** (no subagent fan-out), maintaining a live `used_ranges` ledger per source file so cross-batch overlaps never occur and visual callbacks stay coherent across the essay. *(Use sequence-aligned batches + `conflict_audit.py` only on `> 25 min` timelines.)*
   - Match **Tier 1 (Literal Receipts)** to exact quoted dialogue/plot beats and **Tier 2 (Thematic B-Roll)** to expressive character reactions or visual parallels in `episodes/<ep_code>.txt` (strictly honoring any `*Guideline*.txt` sequence rules).
   - **Mandatory Full-Span `[src_in, src_out]` Subtitle Bleed Audit**:
     - Matching `src_in` to one subtitle line is **not enough**—a `12s` clip can easily hold `4s` past the end of a scene and bleed into an unrelated bedroom, gag, or commercial!
     - Programmatically print and inspect **every subtitle cue overlapping `[src_in - 1.5s, src_out + 0.5s]`** for every picked clip. If dialogue inside `[src_in, src_out]` shifts to a different scene/location, inappropriate gag, or tonal clash, shift `src_in` earlier inside the target scene or split the voiceover beat into two clips.
   - **Selective Visual Contact-Sheet Verification (Silent Visuals, `> 10.0s` Holds & Final-`150s` Ceiling Check)**:
     - Keep `< 10.0s` dialogue-locked picks text-only (unless within a ceilingless episode's final `150s`) to preserve speed and quota.
     - Load `<broll_dir>/episode_ceilings.json` (if present alongside the reference library) so known pre-credit / pre-fade-out animation ceilings are enforced directly at compile time, and persist newly verified ceilings back into `<broll_dir>/episode_ceilings.json`.
     - Automatically flag for visual check every cue that is:
       1. **A Silent / Visual-Action Receipt** (`[Visual Receipt]` with `<= 1` subtitle cue in `[src_in, src_out]`, or silent physical moments named in the script/guideline such as phone texting, prop/necklace breaks, costume/anatomy details, or fight choreography), OR
       2. **A Sustained Hold (`dur_s > 10.0s`)**, OR
       3. **A Scene-Cut Suspect** (`[src_in, src_out]` crosses a `>= 4.5s` internal subtitle silence gap into new dialogue), OR
       4. **A Late-Episode Cue Without a Cached Ceiling** (`src_out_s >= dur_s - 150.0` when `ep_code` is not yet in `episode_ceilings.json`, even if `dur_s <= 10.0s`), to catch end cards, credits, and fade-to-black.
     - Batch-extract lightweight `4`-frame horizontal strips per flagged cue (`start + 0.3s`, `35%`, `70%`, `end - 0.3s` scaled to `320px` width, running `python -u`) stacked `8–10` cues per composite `.jpg` (`scratch/broll_verify_sheet_01.jpg`). Always open temp frames via `with Image.open(tmp) as im: imgs.append(im.copy())` before `tmp.unlink()` to prevent Windows `WinError 32` file locks. Inspect via `read_file`, and re-anchor or split any clip whose frames miss the described visual action or bleed across a hard scene cut, black fade, or credits.

3. **Zero-Overlap, Zero-Shift Compilation & Pacing Guard**:
   - **NEVER invent or guess source timestamps.** Assert every pick's `[src_in, src_out]` lies within `[0, ep.total_frames]` (`src_out = src_in + rec_dur`, `100%` speed) and respects **`src_out_s <= ceiling`** from `<broll_dir>/episode_ceilings.json` (`0` credit or fade-to-black bleeds).
   - Compile via strict validation (`compile_picks.py`): require **100% LLM coverage, `0` same-source overlaps (`> 0.05s`), `0` out-of-bounds cues, `0` credit/fade bleeds, `0` programmatic shifting, `0` unapproved-source clips, and no undocumented fallback**.
   - **Pacing & Anti-Uniformity Assertions**:
     - `picks[i].end_atom_idx + 1 == picks[i+1].start_atom_idx` (`1..K` contiguous),
     - Hard bounds: `min_dur >= 1.8s` and `max_dur <= 22.0s` (unless explicitly overridden by `*Guideline*.txt`),
     - Median clip duration within `6.5s–11.0s`, at least `10%` brisk cuts (`< 5.5s`), at least `10%` sustained holds (`>= 12.0s`), and `std_dev >= 3.0s`.

4. **5-Column Spotting Sheet Deliverable (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll_spotting_sheet.md`)**:
   - Organize chronologically by essay section using:
     `| My Video Timestamp (IN --> OUT) | Audio Cue (Spoken Line) | Source File / Episode | Source Timestamp (IN --> OUT) | Visual Action & Editing Note |`
   - Include editing tags in Column 5: `[Pure B-Roll]`, `[Visual Receipt]`, `[Optional Audio Punch-In]`, `[Split-Screen / Juxtaposition]`.

---

### PHASE 2: REQUESTED INTERCHANGE EXPORTS

Use [the shared delivery workflow](OTIO_Shared_Speech_Editing_Engine.md#delivery-workflow). Run this format-specific compilation for an offline handoff or archive when requested.

> **CRITICAL INTERCHANGE FINDING FOR DAVINCI RESOLVE**:
> - **Use `.otio` (`Resolve_OTIO v1.0`) when delivering interchange into DaVinci Resolve.** Resolve's FCP7 `xmeml` XML importer collapses `5.1` `<track>`s down to mono `[1]` and fails to route cross-stream OBS MKV `<trackindex>` values `> 6` (`25` / `31` collapse to `[0]`).
> - Resolve's native `.otio` importer preserves **`5.1` (`[1,2,3,4,5,6]`)**, **the project’s verified dialogue mapping**, **clip linking (`Link Group ID`)**, and **track enable states (`V1/V2=True`, `V5=False`)** in one click via `File -> Import -> Timeline...`.

#### 1. Compile Primary DaVinci Resolve `.otio` (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll.otio`)
- **Timeline Root**:
  - `"OTIO_SCHEMA": "Timeline.1"`
  - `"metadata": {"Resolve_OTIO": {"Resolve OTIO Meta Version": "1.0"}}`
  - `"global_start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": float(R), "value": 0.0}`
- **Media References (`ExternalReference.1`)**:
  - `"target_url"`: exact Windows path (e.g., `"e:\\Movies\\...\\ep.mp4"`).
  - `"available_range"`: `0.0` to `total_frames` at each file's true `src_fps` (`24000.0 / 1001.0` for `23.976` OBS MKVs; `24.0` for `24.000` B-roll MP4s).
  - `Clip.2` `"source_range"`: encode source start and duration in the tested Resolve adapter rate convention with elapsed-time conversion; record placement is at R.
- **Explicit Gaps & Linking**:
  - For checkerboard tracks (`V1`, `V2`, `A1`, `A2`), track a `cursor = 0` frame counter and insert a `"Gap.1"` (`duration = rec_in - cursor`) before any clip where `rec_in > cursor`, then update `cursor = rec_out`.
  - Assign matching `"Link Group ID"` ints per B-roll cut (`1..M`) across `(V1/A1)` and `(V2/A2)`, and distinct IDs (`1000 + event_num`) across `(V5, A5, A6)` for every camera cut.
- **Track order and channel schema**:
  1. Video 1 and Video 2 contain alternating footage clips. Video 3 contains optional slides. Keep Video 4 empty and place the linked camera edit on Video 5, disabled for standalone OTIO playback. Use the imported HDR template’s track states and mixer when conforming in Resolve.
  2. Audio 1 and Audio 2 carry the original audio of the matching video clips, linked and enabled at 0 dB unless the user requests different mixing. Encode the probed source stream and channels with the corresponding 5.1, stereo or mono layout.
  3. Audio 3 can contain linked silent audio from slide assets. Keep Audio 4 empty. Audio 5 and optional Audio 6 carry the verified centered project inputs linked to Video 5.


#### 2. Compile Companion FCP7 `xmeml version="5"` `.xml` (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll.xml`)
- Encode all `pathurl` paths as RFC-compliant `file://localhost/F:/...` URIs with drive colon unescaped and spaces/special characters URL-encoded.
- Declare each file's probed channel count and set the NTSC flag from its source rate.
- **Bottom-of-Track Rule**: Always append `<enabled>TRUE|FALSE</enabled>` and `<locked>FALSE</locked>` at the **END** of every `<track>` (after all `<clipitem>` elements) so Resolve respects `V1/V2=TRUE` and `V5=FALSE`.
- Encode the project’s selected physical audio channels in `<sourcetrack>` and link the dialogue clips to V5. Use the OTIO for Resolve audio routing.

#### 3. Assemble Directly into the Studio `.drt` Template Timeline (Shared Resolve Prompt Delegation)
Validate the canonical B-roll plan before direct assembly in [Mode 1 of the Resolve assembly workflow](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#full-checkerboard-resolve-delivery). Deliver the same full V1/V2–A1/A2 checkerboard on `-top` and `-bot`. Preserve the imported `1. Assembly <rate> <HDR-or-SDR>` track and Fairlight mixer settings on both timelines, including visibility, mute and solo states, track formats, panners, and bus routing. Keep the approved monologue and alternating cue boundaries. Subdivide the linked B-roll pairs where verified source shots change. Read back both saved timelines and compare the source and record ranges, track states, links, audio mapping, and final frame to the plan and the approved assembly.

---

### PHASE 3: AUTOMATED VERIFICATION GATE & USER IMPORT GUIDE

Run an automated Python verification script before finishing:
1. **Spotting Sheet Audit**: Verify every Markdown table row covers `00:00:00,000` $\rightarrow$ `total_edited_ms` with `<= 2ms` rounding tolerance, zero missing cues, and every source range within probed file duration.
2. **XML & OTIO Continuity Audit**:
   - Check each OTIO `target_url` literally on disk without decoding. Decode only XML `file://localhost/` references.
   - Interleaved `V1` + `V2` and `A1` + `A2` cover `[0, total_edited_frames]` with **zero gaps and zero overlaps** (`s == cursor`, `(out - in) == (end - start)`).
   - Verify V1/V2 footage coverage independently of V3 slides, V5 disabled, original channel layouts and links on A1/A2, and selected centered vocal mappings on A5/A6.
3. **Optional Live Non-Destructive Resolve Check** *(if DaVinci Resolve Scripting API is reachable and user permits verification without leaving artifacts)*:
   - Capture existing Media Pool clip UIDs (`all_clip_ids`) and `orig_tl = proj.GetCurrentTimeline()`.
   - Import into a temporary timeline and compare link IDs, track states and audio mappings against the validated plan. Remove only temporary artifacts and restore the active timeline after the check.

Finish with concise **DaVinci Resolve Import Instructions**:
1. Set Project Settings $\rightarrow$ Master Settings to **`1920x1080` / `R` fps**.
2. **File $\rightarrow$ Import $\rightarrow$ Timeline...** (`Ctrl+Shift+I`) $\rightarrow$ pick **`04_Timelines/B-Roll/<stem>_broll.otio`** with *"Automatically import source clips into media pool"* checked.
3. Check the project’s selected vocal channels and B-roll audio in Fairlight. Use V3 for slides and V5 for presenter cut-ins.
