You are acting as an elite Video Editor and Offline NLE Interchange Engineer (`Resolve_OTIO v1.0` `.otio` / CMX 3600 `.edl` / FCP7 `.xml`).

I have raw **non-talking-head, hybrid talk+action, or visual-montage recordings** in a project folder (`<proj_dir>` — typically camera `.MP4`/`.MOV` clips with 2-channel stereo audio, optional `.ARW`/`.JPG` stills, and optionally a narration script or standalone voiceover `.mkv`/`.wav`). **Nothing has been imported into DaVinci Resolve yet.** Your mission is to inspect the material, **adaptively select the best editing mode for that specific folder**, execute the entire edit offline via Python + FFmpeg + `faster-whisper` (where speech/VO exists), and output ready-to-import timeline interchange files (**`Resolve_OTIO v1.0` `.otio` as the primary DaVinci Resolve deliverable**, plus **CMX 3600 `.edl`** and companion **FCP7 `xmeml v5` `.xml`**), leaving DaVinci Resolve untouched so I can import everything in one click.

---

### Confirm the visual treatment

Apply the [visual treatment choices](OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md#confirm-the-visual-treatment) before proposing or adding supplemental visuals. Choose the base edit mode below from the recorded material. Apply the checkerboard instructions only when full B-roll is selected. Use the [minimal B-roll intercut workflow](OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md) for partial coverage and the [Remotion workflow](OTIO_Remotion_Motion_Graphics_Pipeline.md) when motion graphics are requested.

### ADAPTIVE EXECUTION MODES (AUTO-SELECTED FROM FOLDER MATERIAL)

Never force pure speech-only pruning onto non-talking footage (which would delete silent hands-on action or B-roll). After Phase 0 inspection, select the mode that best fits the folder:

- **Mode V1 (Hybrid Talk + Action Assembly):**
  - *Best for:* Tutorials, repairs, unboxings, or commentary over hands-on work with intermittent on-camera speech and silent action steps.
  - *Behavior:* Uses RMS + `faster-whisper` to prune false starts/stumbles/retakes in spoken segments, **while preserving silent hands-on action** (trimming only unstable head/tail camera-setup shake and flagging overly long static stretches).
  - *Deliverables:* `04_Timelines/Assembly/<stem>.otio` (Primary) + `<stem>.edl` + `<stem>.xml` (`V1` camera + linked `A1` Stereo) + `03_Transcripts/<stem>_edited_timeline.srt` (for spoken beats) + `edit_report.md`.
- **Mode V2 (Visual Selects & Shot Sheet → Ready for Narration):**
  - *Best for:* Multi-clip food, travel, street, or B-roll montages that have **no narration/VO yet** and minimal/no structured speech.
  - *Behavior:* Trims unstable head/tail handles (camera raise/drop), splits long takes into clean `2–8s` visual beats where appropriate, inspects keyframes/contact sheets to describe what happens in each shot, and builds a clean **Visual Selects Timeline** + **Shot Sheet** so I can record or write narration over the assembled visual story.
  - *Deliverables:* `04_Timelines/Assembly/<stem>.otio` (Primary) + `<stem>.edl` + `<stem>.xml` (`V1` selects + linked `A1` Stereo) + `01_Docs/<stem>_shot_sheet.md` + `edit_report.md`.
- **Mode V3 (Narration-Driven Visual Edit):**
  - *Best for:* Any folder that **already has a narration/VO recording** (`.mkv`/`.wav`/`.m4a`) and/or `*narration*.txt` / `*script*.txt` (either provided upfront or recorded as a second pass after Mode V2).
  - *Behavior:* Runs RMS + `faster-whisper` retake pruning on the **VO** to produce `[MY EDIT SRT]`, then spots and cuts the camera clips/stills onto `V1/V2` checkerboard (`5–12s` high-density pacing, `0` black frames) with linked Stereo ambient audio on `A1/A2` and isolated VO on `A5`.
  - *Deliverables:* `04_Timelines/B-Roll/<stem>_narrated.otio` (Primary) + `<stem>_narrated.xml` + `04_Timelines/B-Roll/<stem>_broll_spotting_sheet.md` + `03_Transcripts/<stem>_edited_timeline.srt`.

---

### STANDARD PROJECT FOLDER ARCHITECTURE (NO `o/` FOLDER)

Organize project folders cleanly **before** probing or compiling paths so `.otio`/`.edl`/`.xml` media URLs resolve permanently:

```text
<proj_dir>/
├── 01_Docs/              # *narration*.txt, *script*.txt, *_shot_sheet.md, research/metadata
├── 02_Footage/           # Pure media ONLY (drag-and-drop cleanly into Resolve Media Pool)
│   ├── Camera/           # Full-res camera .MP4/.MOV/.MKV takes (NEVER put .LRF proxies here)
│   ├── Narration/        # Standalone VO recordings (.mkv/.wav/.m4a) if present
│   ├── Proxies/          # DJI .LRF proxies (renamed to .mp4) and Sony .XML/.CTG/.BIN/.dat sidecars
│   ├── Stills/           # .ARW/.JPG/.DNG photos (optional visual inserts)
│   └── B-Roll/           # External inserts if any
├── 03_Transcripts/       # whisper_words_cache.json, cutlist/shot JSONs, *_edited_timeline.srt
├── 04_Timelines/         # Ready-to-import offline timeline deliverables
│   ├── Assembly/         # <stem>.otio, <stem>.edl, <stem>.xml, edit_report.md
│   ├── B-Roll/           # <stem>_narrated.otio, <stem>_narrated.xml, <stem>_broll_spotting_sheet.md
│   └── Markers/          # <stem>_chapter_markers.edl
├── 05_GFX_Audio/         # Motion graphics, title cards, SFX, music stems
├── 06_Renders/           # Final exported MP4s
└── 07_SEO/               # Publishing metadata
    └── Thumbnails/       # Cover thumbnails
```

> **Never create or write files into an `o/` subfolder.** Exclude `.LRF` proxies (move to `02_Footage/Proxies/` and rename `.LRF` $\rightarrow$ `.mp4`) and `.XML`/`.CTG`/`.BIN`/`.dat` sidecars from `02_Footage/Camera/` so they are never accidentally edited or imported as duplicate clips.

---

### PHASE 0: OFFLINE SOURCE DISCOVERY, MATERIAL CLASSIFICATION & `ffprobe` AUDIT

1. **Discover, Separate Media & Co-Locate Reusable Reference Assets (`<proj_dir>`)**:
   - Inspect `<proj_dir>` (or `02_Footage/Camera/`) for chronological full-res video files (`*.mp4`, `*.mov`, `*.mkv`, ordered by filename timestamp or creation time).
   - Move `.LRF` proxies into `02_Footage/Proxies/` and **rename `.LRF` $\rightarrow$ `.mp4`** (they are standard H.264/AAC MP4 containers), move camera sidecars (`.XML`, `.CTG`, `.BIN`, `.dat`) to `02_Footage/Proxies/`, and move stills (`.ARW`, `.JPG`, `.DNG`, `.PNG`) to `02_Footage/Stills/`.
   - Check `01_Docs/` (or `<proj_dir>`) for `*narration*.txt`, `*script*.txt`, `*.md`, `03_Transcripts/` (or `<proj_dir>`) for any raw recording sidecar `*-Rec.srt` (preserved for mandatory retake cross-diffing), and `02_Footage/Narration/` for standalone VO audio/video files.
   - **Reusable Reference Asset Co-Location Rule**: Whenever creating reusable cross-project reference/library assets (transcript indexes, `episodes_txt/`, `episode_ceilings.json`, `build_broll_index.py`, or `*_whisper_fixes.json` for external B-roll libraries), **always place them alongside the original reference media library root** rather than leaving them only inside ephemeral project/scratch folders, and check that reference root first for existing caches before rebuilding.

2. **Probe Exact Video Frame Rate, Packet Count & Audio Layout (`ffprobe`)**:
   - Never assume frame rate or channel layout:
     ```bash
     ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets,r_frame_rate,width,height -show_entries format=duration "<clip>"
     ffprobe -v error -select_streams a -show_entries stream=index,channels,sample_rate,codec_name "<clip>"
     ```
   - Record each clip's exact `src_fps` (`24000/1001`, `60000/1001`, or `24.0`), `total_src_frames` (`nb_read_packets`), resolution, and audio channels (typically `2ch, 48000Hz` Stereo for camera `.MP4`s; or `6×5.1` 36-ch if an OBS `.mkv` VO is present).

3. **Classify Material & Select Mode (`V1` / `V2` / `V3`)**:
   - If a **narration script or standalone VO** exists $\rightarrow$ **Mode V3**.
   - Else run a fast audio energy + Whisper speech-density check on camera clips:
     - If meaningful spoken commentary/explanation is detected alongside hands-on visuals $\rightarrow$ **Mode V1**.
     - If clips are mostly ambient/silent B-roll or short multi-clip montage takes $\rightarrow$ **Mode V2**.

---

### PHASE 1: AUDIO EXTRACTION, WHISPER CACHE & ADAPTIVE VISUAL INSPECTION

1. **Constant Linear Gain Audio Extraction (When Speech or VO Exists — NO `loudnorm` / `dynaudnorm`)**:
   - Measure `max_volume` via `ffmpeg ... -af volumedetect -f null -`.
   - Compute `linear_gain_db = -3.0 - measured_max_peak_db` and extract 16 kHz mono WAV (`-af "volume=<gain_db>dB" -ac 1 -ar 16000`).
   - **Windows CUDA DLL Injection (`transcribe.py` pattern) & Unbuffered Logs (`python -u`)**: Before importing `faster_whisper` on Windows, register `torch/lib` and `site-packages/nvidia/*/bin` via `os.add_dll_directory()` and `PATH` so `cublas64_12.dll` resolves on CUDA; fall back to `device="cpu", compute_type="int8"` only if CUDA is genuinely unavailable. Always invoke long-running probing, Whisper, and contact-sheet scripts with `python -u` so logs stream live instead of buffering.
   - **Isolated `<= 10.0s` RMS-Chunked `faster-whisper` (NEVER Full-File)**: Recursively split any active RMS speech chunk `> 10.0s` at its deepest internal `5 ms` RMS valley (`>= 80 ms` dip, `>= 2.5s` from edges) before transcribing so back-to-back restarts never share one Whisper window; transcribe each `<= 10.0s` chunk individually as an isolated PCM slice (`medium.en` or `large-v3-turbo` on CUDA `float16`, falling back to `base.en` only if constrained; `word_timestamps=True`, `vad_filter=False`, `condition_on_previous_text=False`, `repetition_penalty=1.0`, `no_repeat_ngram_size=0`, `0.25s` zero-silence padding, plus the **Short-Word Blip Guard** for `2–5 frame` spikes `> -35 dBFS`).
   - **Anti-Syllable-Clipping Edge Rule**: Compute chunk RMS on a **high-pass-only waveform (`highpass=f=120`, NEVER `lowpass=f=3500`)** so `3.5–10 kHz` sibilants/plosives are preserved, use a **`5 ms` two-threshold hysteresis edge walk** down to `th_floor = p5 + 3.0 dB` for `25 ms` quantized outward (`floor`/`ceil`), and snap any surgical word split across `±150 ms` to the deepest local `5 ms` valley (never `pin_out=True` `0f` raw Whisper truncation).
   - **Ambient-Noise Hallucination Guard (Preserving Real Stutters)**: Reject any Whisper segment where `no_speech_prob > 0.60`, `avg_logprob < -1.0`, `compression_ratio > 2.4`, non-ASCII characters exceed `25%` (when `language="en"`), or a short chunk (`<= 4` words) has mean word probability `< 0.55`; only reject `>= 3x` n-gram loops when paired with low confidence (`avg_logprob < -0.85` or `no_speech_prob > 0.40`) so genuine spoken stutters remain visible for retake pruning. Auto-load any `*_whisper_fixes.json` from the reference media root when formatting `[MY EDIT SRT]`. Cache to `03_Transcripts/whisper_words_cache.json`.

2. **Adaptive Visual Inspection (Mode V1 Silent Action / Mode V2 / Mode V3)**:
   - Never guess what happens inside non-talking clips. Use `ffmpeg` (via `python -u`) to extract lightweight inspection keyframes/contact sheets into a scratch temp folder (scaled to folder size: e.g., `1` frame every `2–5s` or scene-change frames `select='gt(scene,0.3)'` tiled into contact sheets). When assembling Pillow sheets, always open temp images via `with Image.open(tmp) as im: imgs.append(im.copy())` before `tmp.unlink()` to prevent Windows `WinError 32` file locks.
   - Inspect the contact sheets/frames to identify:
     - Unstable camera-raise / focus-hunt / camera-drop head & tail frames to trim (`~0.3–1.5s`).
     - Distinct visual actions, subjects, close-ups vs. wide shots, and key moments for `01_Docs/<stem>_shot_sheet.md` (Mode V2) or narration beat matching (Mode V3).

---

### PHASE 2: MODE-SPECIFIC CUT SELECTION & DELIVERABLES

- **Mode V1 (Hybrid Talk + Action):**
  - Spoken segments: Apply the **Chronological Winner Rule** + **Anti-Retake & Anti-Deduplication Guard** (cross-diff any raw `*-Rec.srt` against Whisper, flag/sub-split any **stretched word `> 1.25s`** / `> 0.90s` on `<= 4`-char function words or **ghost-speech island `>= 180 ms`** of uncovered `rms_db > th_core`, enforce **`0` cross-event `1–15`-word tail-vs-head overlaps or dangling incomplete-clause tails** across `(E_i, E_{i+1})`, cut multi-take `.wav`s strictly on **Numbered Acoustic Burst Map** valleys, preserve natural mid-take pauses `<= 1.20s` / `<= 29 frames` when zero drops/ghost-speech sit inside them while trimming internal pauses `> 1.20s`, anchor every `src_in`/`src_out` strictly to its `5 ms` hysteresis onset/offset with **tight jump-cut handles `2f` pre / `2–4f` post** so total seam dead air `trail_silence(E_i) + lead_silence(E_{i+1})` lands at `4–6f` (`0.17s–0.25s`, hard cap `<= 0.30s` / `7f`; cap drop-boundary valley walks at `2–3f` pre / `3–4f` post), run the **3-frame outside-boundary RMS guard (`> th_floor + 6.0 dB`)** with straight cuts, and listen through **`scratch/seam_audit.mp3`** + `~90s` assembled spoken `.mp3` chunks via `read_file`).
  - Silent action segments: Keep active hands-on work intact; only trim dead camera-setup/drop tails and flag any overly long static stretches (`> 15s` with minimal change) in `edit_report.md` for optional manual speed-up.
  - Output `04_Timelines/Assembly/edit_report.md` (including any **Spoken-Slip Callouts** observed during `read_file` listening—e.g., fluent word inversions logged with source clip + timeline `MM:SS` rather than Franken-splicing), `03_Transcripts/<stem>_cutlist.json`, and `03_Transcripts/<stem>_edited_timeline.srt` (covering spoken segments). If exporting `04_Timelines/Markers/<stem>_chapter_markers.edl`, read and follow [the SEO Shorts chapter-marker prompt](../SEO/EDL_Shorts_Chapter_Markers.md) in timeline mode and emit `00:00:00:00`-based timecodes (matching `.otio`/`start=0`), include a closing `Outro` marker snapped to the CTA cut boundary **when** a spoken sign-off/CTA exists in the final `~25s` (never inventing a fake `Outro` when absent), and normalize Resolve marker imports dynamically via `tl.GetStartFrame()` (`unsnapped=[]`).

- **Mode V2 (Visual Selects + Shot Sheet):**
  - Trim unstable head/tail frames on each clip; split long multi-action clips into clean visual beats (`~2–8s`) where natural camera/action transitions occur.
  - Output:
    - **`01_Docs/<stem>_shot_sheet.md`**: Table of every kept shot (`Event #`, `Source Clip`, `Src In..Out`, `Timeline TC`, `Duration`, `Visual Description & Action`, `Audio Cue`).
    - `03_Transcripts/<stem>_cutlist.json` and `04_Timelines/Assembly/edit_report.md`.

- **Mode V3 (Narration-Driven Visual Edit):**
  - Generate `[MY EDIT SRT]` (`03_Transcripts/<stem>_edited_timeline.srt`) from the VO using the full **Anti-Retake & Anti-Deduplication Guard** (`*-Rec.srt` cross-diff when present, `0` stretched words `> 1.25s`/`0.90s`, `0` ghost-speech islands `>= 180 ms`, `0` cross-event `1–15`-word tail-vs-head overlaps / dangling incomplete-clause tails, Burst-Mapped `.wav` retake cuts, `0` unscripted adjacent stutters, `>= 75%` script-sentence recall, preserve clean mid-take pauses `<= 1.20s` / `29f` while tightening cut seams to **tight jump-cut handles `2f` pre / `2–4f` post** anchored to `5 ms` hysteresis onset/offset with `trail_silence + lead_silence <= 0.30s` / `7f`, capped valley-seeking drop padding `2–3f`/`3–4f`, 3-frame outside-boundary RMS guard, and **end-to-end `scratch/seam_audit.mp3` + `~90s` assembled VO audio listening via `read_file` BEFORE starting visual spotting**; log any fluent **Spoken-Slip Callouts** with source clip + timeline `MM:SS` in `edit_report.md` without Franken-splicing; straight audio cuts, no audio micro-fades/crossfades).
  - Sub-split any VO block `> 11–12s` at natural clause boundaries (and force a clean split at the onset of any closing CTA/sign-off in the final `~25s` even if punctuation is missing) so visual cuts stay `5–12s`.
  - Match each `[MY EDIT SRT]` beat to the best visually verified camera subclip (or still), setting `src_out = src_in + rec_dur` (`100%` speed, clamped within `[0, clip.total_frames]`) with **`0` black frames** across `0..total_edited_frames`.
  - Write `04_Timelines/B-Roll/<stem>_broll_spotting_sheet.md`. Read and follow [the SEO Shorts chapter-marker prompt](../SEO/EDL_Shorts_Chapter_Markers.md) in timeline mode to export the zero-based `04_Timelines/Markers/<stem>_chapter_markers.edl` using the voiced beats and exact cut boundaries.

---

### PHASE 3: INTERCHANGE COMPILATION (`.otio`, `.edl` & FCP7 `xmeml v5` `.xml`)

1. **Frame-Rate & Timecode Precision**:
   - Target timeline rate defaults to **`24.000 fps`** (`rate: 24.0` in OTIO; `<timebase>24</timebase>`, `<ntsc>FALSE</ntsc>`, NDF start `01:00:00:00` = frame `86400` in XML/EDL). *(If 100% of a folder's clips are `60000/1001` `59.94 fps` and no `24p` VO is present, you may optionally target `59.94` or conform cleanly to `24.0`—state the chosen timeline rate clearly.)*
   - Compute source `in`/`out` frames using each clip's exact `src_fps` (`round(sec * 24000 / 1001)` for `23.976`, `round(sec * 60000 / 1001)` for `59.94`, `round(sec * 24)` for `24.0`). Set timeline `(end - start) == (out - in)` (`100%` speed).

2. **Primary DaVinci Resolve Master — OpenTimelineIO `.otio` (`Resolve_OTIO v1.0`)**:
   - Root: `"OTIO_SCHEMA": "Timeline.1"`, `"metadata": {"Resolve_OTIO": {"Resolve OTIO Meta Version": "1.0"}}`, `"global_start_time": RationalTime(0.0, <timeline_rate>)`.
   - `ExternalReference.1`: exact Windows `"target_url"`, `"available_range"` using each clip's native `src_fps` and `total_src_frames`.
   - **Camera Audio Linked on `A1` (`Stereo`)**:
     - **Mode V1 / V2 Track Layout (`<stem>.otio`: `V1`, `A1`)**:
       - `Video 1` (`"enabled": true`): Camera selects/assembly (`events[]`).
       - `Audio 1` (`"Audio Type": "Stereo"`, `"enabled": true`): Camera stereo audio (`Source Track ID: 0`, `Channels: [{"Source Channel ID": 0, "Source Track ID": 0}, {"Source Channel ID": 1, "Source Track ID": 0}]`), **linked `1:1` with `Video 1`** via matching `"Link Group ID"` ints.
     - **Mode V3 Track Layout (`<stem>_narrated.otio`: `V1–V2`, `A1–A5`)**:
       - `Video 1` (`"enabled": true`) / `Audio 1` (`"Audio Type": "Stereo"`, `"enabled": true`): Odd visual cuts (`1, 3, 5...`), linked `1:1` via `"Link Group ID"`.
       - `Video 2` (`"enabled": true`) / `Audio 2` (`"Audio Type": "Stereo"`, `"enabled": true`): Even visual cuts (`2, 4, 6...`), alternating checkerboard with **100% continuous `0..total_edited_frames` coverage** (`0` black frames), linked `1:1` via `"Link Group ID"`. Insert explicit `"Gap.1"` items on `V1/A1` and `V2/A2` whenever non-contiguous.
       - `Audio 3` & `Audio 4`: Empty `"Mono"` spacer tracks (`"children": []`).
       - `Audio 5`: Centered narration from the project’s verified source stream and channel. For standalone mono audio use stream 0, channel 0.

3. **CMX 3600 `.edl` & Companion FCP7 `xmeml version="5"` `.xml`**:
   - Emit valid CMX 3600 `.edl` (`TITLE:`, `FCM: NON-DROP FRAME`, `001..N`, `AX`, `B`, `C`, `01:00:00:00` record TC, `* FROM CLIP NAME:`, `* SOURCE FILE:`).
   - Emit companion FCP7 `.xml` (`file://localhost/F:/...` RFC URIs, `<enabled>`/`<locked>` placed at the **END** of every `<track>` after all `<clipitem>` elements, and `1:1` `<link>` symmetry).

---

### PHASE 4: OFFLINE VALIDATION GATE & IMPORT INSTRUCTIONS

Before delivering, run an automated Python verification script asserting:
1. **EDL Integrity**: Sequential `001..N`, `rec_out[i] == rec_in[i+1]`, `src_in < src_out <= total_src_frames`, valid `HH:MM:SS:FF` frames, and `1:1` durations.
2. **OTIO & XML Integrity**:
   - `Audio 1` (and `Audio 2` in Mode V3) has `"Audio Type": "Stereo"` with `Source Channel ID` `[0, 1]` on `Source Track ID: 0`, linked `1:1` to `Video 1` (and `Video 2`) via matching `Link Group ID`.
   - Mode V3 has `0..total_edited_frames` checkerboard continuity (`0` gaps, `0` overlaps) and `Audio 5` mapped cleanly to the VO source.
   - All `target_url` / `file://localhost/` paths exist on disk and **zero `.LRF` proxy files** are referenced.
   - `.xml` has `<enabled>`/`<locked>` at the bottom of `<track>` and `1:1` `<link>` symmetry.
3. **Spoken / VO Anti-Retake & Seam-Silence Integrity (Modes V1 & V3)**: Assert `0` stretched words (`> 1.25s`, or `> 0.90s` on `<= 4`-char function words), `0` ghost-speech islands (`>= 180 ms` uncovered active RMS), `0` cross-event `1–15`-word tail-vs-head overlaps or dangling incomplete-clause tails across `(E_i, E_{i+1})`, **`trail_silence(E_i) + lead_silence(E_{i+1}) <= 0.30s` (`7 frames`)** across cut seams (`<= 0.45s` / `11 frames` only for intentional chapter beats, while leaving clean mid-take pauses `<= 1.20s` intact), `0` unscripted adjacent duplicate words/phrases in `[MY EDIT SRT]`, `>= 75%` content-word recall per script sentence (when a script exists, unless verified as intentional rewrite/skip), and end-to-end `scratch/seam_audit.mp3` + `~90s` assembled audio listening sign-off.

Finish by providing concise **DaVinci Resolve Import Instructions**:
1. Set Project Settings $\rightarrow$ Master Settings to match the project resolution and timeline frame rate (e.g., `1920x1080` or `3840x2160` / `24` fps).
2. **File $\rightarrow$ Import $\rightarrow$ Timeline...** (`Ctrl+Shift+I`) $\rightarrow$ select the primary `.otio` (`04_Timelines/Assembly/<stem>.otio` or `04_Timelines/B-Roll/<stem>_narrated.otio`) with *"Automatically import source clips into media pool"* checked.
3. In Mode V2, use `01_Docs/<stem>_shot_sheet.md` alongside the imported timeline to record or draft narration; in Mode V3, normalize `A5` VO (`-14 LUFS`) and trim/duck `A1`/`A2` ambient stereo audio in Fairlight as desired.
