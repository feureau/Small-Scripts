You are acting as an elite Video Editor, Archival Producer, and Offline NLE Interchange Engineer (`Resolve_OTIO v1.0` `.otio` / FCP7 `xmeml v5` `.xml`).

I have an edited talking-head / video-essay assembly in a project folder (`<proj_dir>` — typically an existing cutlist JSON, `[MY EDIT SRT]` `*_edited_timeline.srt`, `.edl`/`.xml`, or raw recording + monologue script) **AND** a local B-roll media library (`<broll_dir>` containing episodic/movie `.mp4`/`.mkv` video files paired with `.srt` subtitles or timestamped `.txt` transcripts).

**Nothing needs to be modified inside DaVinci Resolve.** Your mission is to spot the entire timeline offline, validate every timestamp and stream layout programmatically via Python + `ffprobe`, and compile a standalone one-click **`Resolve_OTIO v1.0` `.otio`** master timeline (plus a companion FCP7 `.xml` and 5-column Markdown spotting sheet) so I can import the complete multi-track edit into DaVinci Resolve in one step.

---

### QUICK CLARIFICATION CHECK (Ask Before Compiling Only If Ambiguous)

Confirm or default cleanly to:
1. **Track Layout**: **Option B (Recommended Default)** — Checkerboard B-roll on `V1/A1` & `V2/A2` (`enabled=true`) with Camera A-roll tucked on `V3` (`enabled=false`) for optional 1-click cut-ins. *(Alternative Option A: Camera on `V1`, B-roll checkerboard on `V2`–`V3`.)*
2. **B-Roll Audio (`A1`/`A2`)**: Preserve **original channel layout (`5.1` `[1..6]`, `Stereo` `[1..2]`, or `Mono` `[1]`)** at `0 dB` (unmuted) for Fairlight mixing / punch-ins (or mute if explicitly requested).
3. **Talking-Head Audio Routing (`A5`/`A6`)**: For multi-track OBS `.mkv` recordings (6×5.1 streams = 36 channels), route **OBS Track 5 (`Ch 25`)** to `A5`, and populate **`A6` (`Ch 31`, OBS Track 6)** only when `0:a:5` has active signal (`max_volume > -50.0 dB`) or is explicitly requested (otherwise keep `Audio 6` as an empty `"Mono"` spacer track).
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
     ffprobe -v error -show_entries stream=index,codec_type,codec_name,channels,r_frame_rate,nb_read_packets,width,height:stream_tags=language,title -count_packets -show_entries format=duration "<media_file>"
     ```
   - Record per file:
     - `src_fps`: e.g. `24.0` (`24/1`) vs `24000/1001` (`23.976`).
     - `total_frames` (`nb_read_packets`, or fallback `round(duration * src_fps)`).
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
   - Compile via strict validation (`compile_picks.py`): require **100% LLM coverage, `0` same-source overlaps (`> 0.05s`), `0` out-of-bounds cues, `0` credit/fade bleeds, `0` programmatic shifting, `0` unapproved-source clips, and `0` fallback**.
   - **Pacing & Anti-Uniformity Assertions**:
     - `picks[i].end_atom_idx + 1 == picks[i+1].start_atom_idx` (`1..K` contiguous),
     - Hard bounds: `min_dur >= 1.8s` and `max_dur <= 22.0s` (unless explicitly overridden by `*Guideline*.txt`),
     - Median clip duration within `6.5s–11.0s`, at least `10%` brisk cuts (`< 5.5s`), at least `10%` sustained holds (`>= 12.0s`), and `std_dev >= 3.0s`.

4. **5-Column Spotting Sheet Deliverable (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll_spotting_sheet.md`)**:
   - Organize chronologically by essay section using:
     `| My Video Timestamp (IN --> OUT) | Audio Cue (Spoken Line) | Source File / Episode | Source Timestamp (IN --> OUT) | Visual Action & Editing Note |`
   - Include editing tags in Column 5: `[Pure B-Roll]`, `[Visual Receipt]`, `[Optional Audio Punch-In]`, `[Split-Screen / Juxtaposition]`.

---

### PHASE 2: PRIMARY RESOLVE `.otio` & COMPANION FCP7 `.xml` COMPILATION

> **CRITICAL INTERCHANGE FINDING FOR DAVINCI RESOLVE**:
> - **Use `.otio` (`Resolve_OTIO v1.0`) as the primary deliverable for DaVinci Resolve.** Resolve's FCP7 `xmeml` XML importer collapses `5.1` `<track>`s down to mono `[1]` and fails to route cross-stream OBS MKV `<trackindex>` values `> 6` (`25` / `31` collapse to `[0]`).
> - Resolve's native `.otio` importer preserves **`5.1` (`[1,2,3,4,5,6]`)**, **per-stream OBS channels (`25` & `31`)**, **clip linking (`Link Group ID`)**, and **track enable states (`V1/V2=True`, `V3=False`)** in one click via `File -> Import -> Timeline...`.

#### 1. Compile Primary DaVinci Resolve `.otio` (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll.otio`)
- **Timeline Root**:
  - `"OTIO_SCHEMA": "Timeline.1"`
  - `"metadata": {"Resolve_OTIO": {"Resolve OTIO Meta Version": "1.0"}}`
  - `"global_start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 0.0}`
- **Media References (`ExternalReference.1`)**:
  - `"target_url"`: exact Windows path (e.g., `"e:\\Movies\\...\\ep.mp4"`).
  - `"available_range"`: `0.0` to `total_frames` at each file's true `src_fps` (`24000.0 / 1001.0` for `23.976` OBS MKVs; `24.0` for `24.000` B-roll MP4s).
  - `Clip.2` `"source_range"`: `start_time` at `src_in` frames, `duration` at `rec_dur` frames (`rate: 24.0`).
- **Explicit Gaps & Linking**:
  - For checkerboard tracks (`V1`, `V2`, `A1`, `A2`), track a `cursor = 0` frame counter and insert a `"Gap.1"` (`duration = rec_in - cursor`) before any clip where `rec_in > cursor`, then update `cursor = rec_out`.
  - Assign matching `"Link Group ID"` ints per B-roll cut (`1..M`) across `(V1/A1)` and `(V2/A2)`, and distinct IDs (`1000 + event_num`) across `(V3, A5, A6)` for every camera cut.
- **Exact Track Order & Audio Channel Schema (Layout B)**:
  1. `Video 1` (`"kind": "Video"`, `"enabled": true`): Odd B-Roll (`clip_idx` 1, 3, 5...).
  2. `Video 2` (`"kind": "Video"`, `"enabled": true`): Even B-Roll (`clip_idx` 2, 4, 6...).
  3. `Video 3` (`"kind": "Video"`, `"enabled": false`): Camera A-Roll (`events[]`), locked=`false`, disabled by default.
  4. `Audio 1` (`"kind": "Audio"`, `"enabled": true`, `"Audio Type": "5.1"`*): Odd B-Roll (`"Channels": [{"Source Channel ID": c, "Source Track ID": 0} for c in range(6)]` for 5.1; adapt `[0, 1]` + `"Stereo"` or `[0]` + `"Mono"` if `ffprobe` shows 2ch/1ch).
  5. `Audio 2` (`"kind": "Audio"`, `"enabled": true`, `"Audio Type": "5.1"`*): Even B-Roll (`"Channels"` matching `A1`). *(If B-roll sources mix 5.1 and Stereo, either set track `"Audio Type": "5.1"` mapping `[0,1]` cleanly or keep uniform source track formatting.)*
  6. `Audio 3` (`"kind": "Audio"`, `"enabled": true`, `"Audio Type": "Mono"`, `"children": []`): Empty spacer.
  7. `Audio 4` (`"kind": "Audio"`, `"enabled": true`, `"Audio Type": "Mono"`, `"children": []`): Empty spacer.
  8. `Audio 5` (`"kind": "Audio"`, `"enabled": true`, `"Audio Type": "Mono"`): Camera A-Roll OBS Track 5 (`"Channels": [{"Source Channel ID": 0, "Source Track ID": 4}]` $\rightarrow$ Resolve Channel **`25`**).
  9. `Audio 6` (`"kind": "Audio"`, `"enabled": true`, `"Audio Type": "Mono"`): Camera A-Roll OBS Track 6 (`"Channels": [{"Source Channel ID": 0, "Source Track ID": 5}]` $\rightarrow$ Resolve Channel **`31`**).

#### 2. Compile Companion FCP7 `xmeml version="5"` `.xml` (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll.xml`)
- Encode all `pathurl` paths as RFC-compliant `file://localhost/F:/...` URIs with drive colon unescaped and spaces/special characters URL-encoded.
- Declare `<channelcount>36</channelcount>` on 6×5.1 OBS MKVs (`ntsc="TRUE"`), and exact `ep_channels` on `24.000` MP4s (`ntsc="FALSE"`).
- **Bottom-of-Track Rule**: Always append `<enabled>TRUE|FALSE</enabled>` and `<locked>FALSE</locked>` at the **END** of every `<track>` (after all `<clipitem>` elements) so Resolve respects `V1/V2=TRUE` and `V3=FALSE`.
- Emit `<sourcetrack><trackindex>25</trackindex></sourcetrack>` on `A5` and `<trackindex>31</trackindex>` on `A6`, linked `1:1` with `V3`. *(State explicitly in your final handoff that Resolve flattens `.xml` audio tracks, whereas `.otio` preserves true `5.1` + `Ch 25`/`31`.)*

#### 3. Assemble Directly into the Studio `.drt` Template Timeline (DaVinci Resolve MCP / `DaVinciResolveScript`)
When assembling or updating a project inside DaVinci Resolve (via the `DaVinci Resolve` MCP `run_script` tool—or falling back cleanly to the official `DaVinciResolveScript` module in `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules` if the MCP tool is disconnected while Resolve is open):
- **Mandatory `.drt` Template Import (NEVER `CreateEmptyTimeline`)**:
  - If creating a new project, name it after `<proj_dir>` and set `timelineResolutionWidth="1920"`, `timelineResolutionHeight="1080"`, `timelineFrameRate="24"`, `timelinePlaybackFrameRate="24"`.
  - Organize source media into Media Pool bins (`02_Footage/Camera` for A-roll MKVs, `02_Footage/B-Roll` for referenced B-roll files, and `04_Timelines` for timelines).
  - **Always import `f:\GitHub\Small-Scripts\DaVinci Resolve\1. Assembly 24p HDR.drt`** (or the matching `SDR` / `60p` studio `.drt`) into `04_Timelines` via `mp.ImportTimelineFromFile(...)`, call `project.SetCurrentTimeline(tl)`, and immediately rename it by replacing `"Assembly"` with the project name (`tl.SetName(tl.GetName().replace("Assembly", project.GetName()))`, e.g., `1. 2026-11-24 - District 8 Hospital Helper 24p HDR`) so all `12` video tracks, `13` Fairlight audio tracks (`dolbyatmos5.1.2` `A1–A4`, `Vocal 1` `A5`, `Vocal 2` `A6`), buses, and HDR color settings are preserved. **Never call `mp.CreateEmptyTimeline(...)` unless the user explicitly asks for a blank non-template timeline.**
  - **CRITICAL — Deliver Render `TargetDir` Must Be Set & Verified AFTER Timeline Activation**:
    - Calling `project.SetRenderSettings({"TargetDir": ...})` before activating the `.drt` timeline is dropped/reset by Resolve. Always call `ok_render = project.SetRenderSettings({"TargetDir": r"<proj_dir>\06_Renders"})` **after** `project.SetCurrentTimeline(tl)` (and re-apply before `SaveProject()`), verifying via a temporary render job (`AddRenderJob` $\rightarrow$ check `TargetDir` $\rightarrow$ `DeleteRenderJob`).
- **10s MCP Timeout Batching Guard**:
  - `mp.ImportMedia(...)`: batch `<= 5–6` large MKV/MP4 files per call.
  - `mp.AppendToTimeline(...)`: batch `<= 36–45` B-roll cues (`<= 72–90` video+audio items) or `<= 35` A-roll events per call.
  - `tl.SetClipsLinked(...)`: batch `<= 90` pairs per call.
- **Dynamic Multi-Stream `SetAudioMapping` (Zero Commentary / Multi-Stream Spill)**:
  - **NEVER hardcode `"embedded_audio_channels": 6`** on B-roll files! Blu-ray/movie `.mp4`/`.mkv` rips frequently embed `2–4` 6-channel streams (`12`, `18`, or `24` total channels — director commentary, foreign dubs, stereo downmix); hardcoding `6` returns `False` and spills commentary streams onto `A3–A8`.
  - On **every** imported B-roll `MediaPoolItem`, dynamically inspect `orig = json.loads(mpi.GetAudioMapping())`, read `emb = orig.get("embedded_audio_channels", 6)` and primary stream channel count (`6` $\rightarrow$ `[1,2,3,4,5,6]` `"5.1"`, `2` $\rightarrow$ `[1,2]` `"Stereo"`, `1` $\rightarrow$ `[1]` `"Mono"`), map **only track `"1"`**, and assert `ok is True` **before** appending:
    ```python
    orig = json.loads(mpi.GetAudioMapping())
    emb = orig.get("embedded_audio_channels", 6)
    ok = mpi.SetAudioMapping(json.dumps({
        "embedded_audio_channels": emb,
        "linked_audio": {},
        "track_mapping": {"1": {"channel_idx": [1,2,3,4,5,6], "mute": False, "type": "5.1"}}
    }))
    assert ok, f"SetAudioMapping failed on {mpi.GetName()}"
    ```
  - Apply the same pre-append `SetAudioMapping` on the 36-ch Camera MKV (`"1": {"channel_idx": [25], "mute": False, "type": "Mono"}`, plus `"2": {"channel_idx": [31], "mute": False, "type": "Mono"}` when `0:a:5` has active signal `> -50.0 dB`) so `AppendToTimeline` (`trackIndex=5, mediaType=2`) populates `A5` (`Vocal 1`) and `A6` (`Vocal 2`) cleanly with **zero spill** onto `A7–A10` (and delete any residual items on `A3`/`A4`/`A7–A10` if refreshing an older timeline).
- **Non-Destructive B-Roll Refresh**: When regenerating B-roll on an already-assembled timeline, duplicate a backup timeline first, then delete **only** `V1`/`V2` and `A1`/`A2`, leaving `V5`/`A5`/`A6` (A-roll), `V8` adjustment clips, and `Blue` markers intact.
- **Explicit Linking, Disabled `V5` Camera Track, Markers & Save**:
  - Link `(V1, A1)`, `(V2, A2)`, and `(V5, A5[, A6])` via `tl.SetClipsLinked(..., True)`.
  - **Disable `V5` (`tl.SetTrackEnable("video", 5, False)`)** when A-roll is tucked on `V5` so `V1`/`V2` checkerboard B-roll is visible underneath `V8` look/adjustment clips (`V1`, `V2`, and `V8` remain enabled).
  - When applying `04_Timelines/Markers/<stem>_chapter_markers.edl` (`00:00:00:00`-based to match `1. Assembly 24p HDR.drt` `start=0`, or legacy `01:00:00:00`), compute `tc_offset` dynamically against `tl.GetStartFrame()` (`-86400` if `markers[0][0] >= 86400 and tl.GetStartFrame() == 0`) so markers always snap cleanly (`unsnapped=[]`). If a spoken CTA/sign-off exists at the end of `[MY EDIT SRT]`, ensure a closing `Outro` marker is snapped to that CTA cut boundary; if no CTA exists, never invent a dummy `Outro` marker.
  - Verify `0` gaps and `0` overlaps across `V1+V2` (`0..total_edited_frames`) and `V5`/`A5`, `0` spill on `A3`/`A4`/`A7+` (checking `max(it.GetEnd())` on `V1`/`V2`/`V5` rather than `tl.GetEndFrame()` alone, since pre-built `.drt` Adjustment Clips on `V8` may extend past `total_edited_frames`), and save via **`resolve.GetProjectManager().SaveProject()`**.

---

### PHASE 3: AUTOMATED VERIFICATION GATE & USER IMPORT GUIDE

Run an automated Python verification script before finishing:
1. **Spotting Sheet Audit**: Verify every Markdown table row covers `00:00:00,000` $\rightarrow$ `total_edited_ms` with `<= 2ms` rounding tolerance, zero missing cues, and every source range within probed file duration.
2. **XML & OTIO Continuity Audit**:
   - Every `target_url` / decoded `file://localhost/` URI exists on disk.
   - Interleaved `V1` + `V2` and `A1` + `A2` cover `[0, total_edited_frames]` with **zero gaps and zero overlaps** (`s == cursor`, `(out - in) == (end - start)`).
   - OTIO metadata asserts `Video 1/2 enabled=True`, `Video 3 enabled=False`, `Audio 1/2 Audio Type="5.1"` (`[0..5]`), `Audio 5 Source Track ID=4`, `Audio 6 Source Track ID=5`.
3. **Optional Live Non-Destructive Resolve Check** *(if DaVinci Resolve Scripting API is reachable and user permits verification without leaving artifacts)*:
   - Capture existing Media Pool clip UIDs (`all_clip_ids`) and `orig_tl = proj.GetCurrentTimeline()`.
   - Import `<stem>_broll.otio` into a temporary bin (`TEMP_VERIFY_BIN`) and temp timeline (`TEMP_VERIFY_OTIO`), assert `GetIsTrackEnabled`, `GetTrackSubType`, and `GetSourceAudioChannelMapping()` return `5.1 [1..6]` on `A1`/`A2`, `[25]` on `A5`, and `[31]` on `A6`, then **immediately delete** the temp timeline, newly imported clips, and temp bin in a `finally:` block—restoring `orig_tl` untouched.

Finish with concise **DaVinci Resolve Import Instructions**:
1. Set Project Settings $\rightarrow$ Master Settings to **`1920x1080` / `24` fps**.
2. **File $\rightarrow$ Import $\rightarrow$ Timeline...** (`Ctrl+Shift+I`) $\rightarrow$ pick **`04_Timelines/B-Roll/<stem>_broll.otio`** with *"Automatically import source clips into media pool"* checked.
3. Right-click **`A5`** (`Ch 25`) / **`A6`** (`Ch 31`) vocals $\rightarrow$ **Normalize Audio Levels...** (`-14 LUFS` or `-3 dBFS`), then balance `A1`/`A2` `5.1` B-roll tracks in Fairlight or toggle `V3` on for camera cut-ins.
