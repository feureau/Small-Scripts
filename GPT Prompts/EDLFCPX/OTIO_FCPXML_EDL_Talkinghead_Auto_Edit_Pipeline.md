> **Before execution, read the [shared frame-rate contract](OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

> **Governing Skill:** [video-speech-edit](../skills/EDLFCPX/video-speech-edit/SKILL.md)
> **Required workflow** — Read the [shared Resolve interchange and speech safeguards](OTIO_Resolve_Interoperability.md) before execution. Check the final spoken CTA independently from the script. Audit all removed speech and deliver the requested presenter layer. This takes precedence over conflicting defaults below.

You are acting as an elite Video Editor and Offline NLE Interchange Engineer (`Resolve_OTIO v1.0` `.otio` / CMX 3600 `.edl` / FCP7 `.xml`).

For presenter edits, apply [shared presenter pacing](OTIO_Shared_Speech_Editing_Engine.md#presenter-pacing-from-natural-delivery) before visual timing and after live revisions. Natural cadence overrides all fixed padding and silence budgets below. Measure clean uninterrupted examples from this speaker and session first. Use the shared fallback ranges only where evidence is insufficient. Preserve deliberate holds.

I have raw talking-head / video-essay recordings in a project folder (`<proj_dir>` — typically sequential OBS `.mkv` files plus a ground-truth monologue script `* - monologue.txt`), and optionally a local B-roll media library with `.srt` / `.txt` transcripts. **Nothing has been imported into DaVinci Resolve yet.** Your mission is to execute the entire edit offline via Python + FFmpeg + `faster-whisper` and output ready-to-import timeline interchange files (**`Resolve_OTIO v1.0` `.otio` as the primary DaVinci Resolve deliverable**, plus **CMX 3600 `.edl`** and companion **FCP7 `xmeml v5` `.xml`**), `[MY EDIT SRT]`, and (when B-roll is provided) a verified 5-column B-roll spotting sheet—leaving DaVinci Resolve completely untouched so I can import everything in one click.

> **Required shared engine:** Read and follow the [shared speech editing, timing and verification contract](OTIO_Shared_Speech_Editing_Engine.md) before execution. It supersedes conflicting backend, timebase, cache and QA instructions; preserve all project-specific editorial, routing, track-layout and deliverable policies. Do not assume any proposed CLI is installed.

---

### Confirm the visual treatment

Before planning or starting a visual pass, ask the user to choose B-roll coverage and motion graphics separately if either choice is open.

- **B-roll coverage:** Monologue only, partial B-roll with the presenter visible between cutaways, or 100% B-roll checkerboard with continuous coverage across V1/V2.
- **Motion graphics:** Create motion graphics or skip them. This choice can be combined with either B-roll layout or used with the monologue alone.

Only 100% checkerboard B-roll uses the [two-timeline Resolve layout](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#full-checkerboard-resolve-delivery). Use one **1920 × 1080** working timeline for monologue, partial B-roll, or motion graphics on either. Apply the [shared bin organization](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#shared-media-pool-organization).

Use choices already stated for the current project and ask only about unanswered choices. A request limited to monologue cleanup or an existing approved plan can proceed immediately. The presence of a media library or a plan file does not establish a new visual preference.

### EXECUTION MODES

- **Mode A (Monologue assembly only).** Clean the narration and deliver the canonical cutlist, edited words, captions and review report. When Resolve is requested, assemble directly with linked camera and verified vocals. Use the shared delivery workflow for any requested interchange.
- **Mode B (Monologue + checkerboard B-roll).** Build on the reviewed Mode A narration. Produce the verified cue plan and spotting sheet, then conform the full V1/A1 and V2/A2 checkerboard with optional V3 slides and linked narration on V5/A5 and optional A6. Follow the template states on live timelines.

For partial B-roll, run Mode A and use the [minimal B-roll intercut workflow](OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md). For a requested motion graphics pass after the assembly is ready, use the [Remotion motion graphics workflow](OTIO_Remotion_Motion_Graphics_Pipeline.md).

---

### STANDARD PROJECT FOLDER ARCHITECTURE (NO `o/` FOLDER)

Organize project folders cleanly **before** probing or compiling paths so `.otio`/`.edl`/`.xml` media URLs resolve permanently:

```text
<proj_dir>/
├── 01_Docs/              # *monologue*.txt, *-research.md, YouTube metadata, prompts_used/, scripts_used/
├── 02_Footage/           # Pure media ONLY (drag-and-drop cleanly into Resolve Media Pool)
│   ├── Camera/           # Raw OBS .mkv takes
│   └── B-Roll/           # Downloaded inserts / visual receipts
├── 03_Transcripts/       # Sidecar .srt takes, whisper_words_cache.json, cutlist/broll JSONs, *_edited_timeline.srt
├── 04_Timelines/         # Ready-to-import offline timeline deliverables
│   ├── Assembly/         # <stem>.otio, <stem>.edl, <stem>.xml, edit_report.md
│   ├── B-Roll/           # <stem>_broll.otio, <stem>_broll.xml, <stem>_broll_spotting_sheet.md
│   └── Markers/          # <stem>_chapter_markers.edl
├── 05_GFX_Audio/         # Motion graphics, title cards, SFX, music stems
├── 06_Renders/           # Final exported MP4s (longform + vertical Shorts)
├── 07_SEO/               # Titles, descriptions, metadata and other publishing assets
│   └── Thumbnails/       # Long-form and Shorts covers
└── scratch/              # Project-local seam_audit.mp3, probes, intermediate WAVs
```

> **Never create or write files into an `o/` subfolder, and never write scratch files, contact sheets, or `_pipeline_work/` folders into the parent filmmaking root.** Keep all scratch artifacts inside `<proj_dir>/scratch/` and save copies of the prompts (`<proj_dir>/01_Docs/prompts_used/`) and scripts (`<proj_dir>/01_Docs/scripts_used/`) used for the run inside the project itself. *(When opening an already-populated legacy project whose raw clips live in `<proj_dir>/v/` or root, organize into `01_Docs/` + `02_Footage/Camera/` + `03_Transcripts/` first—unless the user explicitly asks to keep existing paths unchanged.)*

---

### PHASE 0: OFFLINE SOURCE DISCOVERY, AUDIO STREAM AUDIT & SCRIPT BACKBONE

0. **System Python, Canonical Engine & ASR Backend Weights Preflight (before any transcription work)**:
   - **Use system Python (`C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe`)** where `torch`, `faster_whisper`, `ctranslate2`, `transformers`, `opentimelineio`, and `speech_edit_engine` are already installed — **do NOT** create local venvs or `.unsloth-packages` side-installs.
   - Verify `import speech_edit_engine` resolves to the canonical installed repo (`F:\GitHub\Small-Scripts\GPT Prompts\EDLFCPX\speech_edit_engine`, see `ENVIRONMENT_AND_ENGINE.md`). **Never** build a stripped-down duplicate engine under `D:\Programming\`.
   - Set `HF_HOME=F:\Program Files\AI\hf_cache` and `HF_HUB_OFFLINE=1` (`local_files_only=True`) so models load from the existing system cache and **never** re-download into `D:\Filmmaking\.cache`.
   - Verify that **every** ASR backend the pipeline may invoke has its weights cached and loads offline *before* Phase 1 begins: the production baseline (Faster Whisper) **and** the independent verification model (Parakeet TDT v3). Check the configured `HF_HOME` cache directory for each model repository and run a `local_files_only=True` load smoke test (processor + model) for each.
   - If a backend's weights are missing and no network is available, **declare it unavailable up front** and record which pipeline stages will run degraded (e.g., "Parakeet verification pending — acoustic-only verification"). Never discover a missing weight mid-pipeline, and never present a deliverable as fully verified when the verification backend could not run.
   - Record the result (model ID, cache path, load status, device) in the project QA notes alongside the probe manifest.

1. **Discover Source Clips, Raw Sidecar `.srt`s & Reference Script (`<proj_dir>`)**:
   - Inspect `<proj_dir>/02_Footage/Camera/` (falling back to `<proj_dir>/v/` or `<proj_dir>` if legacy) for chronological raw video files (`*.mkv`, `*.mp4`, ordered by `YYYY-MM-DD_HH-MM-SS-Rec` timestamp or creation order).
   - Discover any raw recording sidecar `*.srt` files (`03_Transcripts/*-Rec.srt`, `v/*.srt`, or `<proj_dir>/*.srt`, excluding `*_edited_timeline.srt`). Live rolling OBS sidecar `.srt`s never perform 30-second lookahead deduplication, making them a mandatory retake cross-check reference in Phase 2 whenever present.
   - Locate `*monologue*.txt` first in `01_Docs/` (or `<proj_dir>` fallback, falling back to `*essay*.txt` or `*.md`).
   - **Improv & On-Camera Rewrite Protection Rule**: Treat `* - monologue.txt` as a **narrative backbone and retake-detection map, NEVER as a rigid verbatim filter**. Keep 100% of fluent spontaneous riffing, jokes, and on-camera rewordings; only prune aborted false starts, stumbles, and earlier takes of restarted lines.

2. **Probe Exact Video Frame Rate & Packet Count (`ffprobe`)**:
   - Probe each OBS and library source independently and bind the approved timeline rate R before mapping cuts.
     ```bash
     ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames,r_frame_rate,width,height -show_entries format=duration "<clip>"
     ```
   - Record each source clip's exact `src_fps` (`24000/1001` vs `24.0`), `total_src_frames` (`nb_read_frames`), and `ntsc_flag` (`"TRUE"` for `23.976`, `"FALSE"` for `24.000`).

3. **Probe OBS audio streams and select the project routing.**
   - Record each stream's channel count and the selected vocal channel. Convert to a one-based embedded index as `1 + preceding stream channel counts + zero-based channel within the stream`. Write the actual zero-based stream/channel selection for OTIO and the verified physical index for Resolve.
   - Use OTIO as the primary Resolve deliverable. FCP7 XML can flatten surround tracks and fail to restore embedded channel indices.

   - Run `ffprobe` + `ffmpeg` `astats` / `volumedetect` across all audio streams (`0:a:0..N`) on the primary recording to verify channel count, active vocal streams, and exact per-channel RMS/peak dB levels:
     ```bash
     ffmpeg -y -i "<clip.mkv>" -map 0:a:<stream_idx> -t 60 -af astats=metadata=0:reset=0 -f null -
     ```
   - Select an active vocal input for A5 using the project's confirmed routing and the measured stream layout. Populate A6 only when a second independent input is selected for this edit.

4. **(Mode B Only) Discover Editing Guidelines, Co-Locate & Reuse Shared Series B-Roll Caches (`<broll_dir>/`)**:
   - Read any `01_Docs/*Guideline*.txt` / `*Editing*.md` in full and strictly enforce its **approved film/season allowlist**, **Sequence map (`Seq A..K`)**, and sequence pacing directives.
   - **Shared Library Cache Co-Location & Reuse Rule**: Whenever creating reusable cross-project reference/library assets (`broll_transcript_index.json`, `episodes_txt/`, `build_broll_index.py`, `episode_ceilings.json`, `*_whisper_fixes.json`), **always place them directly alongside the original reference media library root (`<broll_dir>/`)** (e.g., `E:\Movies\Hellaverse\Helluva Boss\`) rather than burying them only inside ephemeral project or scratch folders. Before probing/indexing a B-roll folder, check `<broll_dir>/` for an existing `broll_transcript_index.json` / `episodes_txt/` and reuse them directly whenever episode counts match (or re-run `<broll_dir>/build_broll_index.py` when new episodes are added).
   - Otherwise, run `python -u` (unbuffered stdout so progress streams live) to probe every approved B-roll `.mp4`/`.mkv` with `ffprobe` (`duration`, `total_frames`, `width`, `height`, `r_frame_rate`, primary `audio_channels`, total `embedded_audio_channels` across multi-stream rips, and embedded `subtitle` streams), and index **100% of approved B-roll files** into `<broll_dir>/broll_transcript_index.json` (plus copy/reference in `03_Transcripts/`) via the **3-Stage Waterfall**: (1) match existing external `.srt`/`.vtt`/`.txt` (`srt/`, `Subs/`, same-stem); (2) if missing, extract any embedded English non-commentary text subtitle stream (`subrip`/`mov_text`/`ass`/`webvtt`) via `ffmpeg -map 0:<sub_idx> "<broll_dir>/srt/<stem>.srt"`; (3) only if neither exists, transcribe `0:a:0` on GPU via `faster-whisper` (`vad_filter=True`) and save `<stem>.srt` to `srt/`.

---

### PHASE 1: CONSTANT-GAIN EXTRACTION, RMS CHUNKING & WHISPER CACHE

1. **Constant Linear Gain Normalization (NO `loudnorm` / `dynaudnorm`)**:
   - **Project audio routing.** Follow the [verified raw input rule](OTIO_Shared_Speech_Editing_Engine.md#1-canonical-source-evidence-before-selecting-takes). For a single narration input, use the per-file verified raw OBS Track 6 channel for analysis and centered mono A5 by default. Six stereo streams expose that input on embedded channels 11 and 12. Probe each side. OBS Track 5 is a separate input. Keep any requested second feed on its own mono track and leave unused tracks empty. Honor an explicit project mapping. Record any intentional difference between analysis and playback.
   - Raw OBS mic streams (`0:a:4` or `0:a:5`) can record quietly (e.g., `-40 dBFS` to `-72 dBFS` RMS).
   - Compute `linear_gain_db = -3.0 - measured_max_peak_db` (clamped cleanly so peaks hit `~ -3 dBFS` with zero clipping).
   - Extract 16 kHz mono WAV into a scratch temp folder using **constant linear gain** (`-af volume=<gain>dB`)—**NEVER use dynamic filters like `loudnorm` or `dynaudnorm`**, which pump background room noise during pauses and break silence detection:
     ```bash
     ffmpeg -y -i "<clip.mkv>" -map 0:a:<target_stream> -af "pan=mono|c0=c<target_channel>,volume=<gain_db>dB" -ar 16000 "<temp_wav>"
     ```

2. **Canonical speech evidence (primary processing)**: Follow sections 0–1 of the [shared speech editing, timing and verification contract](OTIO_Shared_Speech_Editing_Engine.md). Evaluate CrisperWhisper verbatim + Nyra alignment on CUDA; promote only after licensing, smoke tests and comparative acceptance. Preserve raw words, phones, cutoffs, provenance and low-confidence findings. Retain Faster Whisper below as a baseline and localized recovery backend, not a mandatory second full decode.

3. **Legacy baseline / targeted recovery: RMS-Chunked Whisper Transcription (`<= 10.0s` Isolation, Anti-Deduplication & Full-Band Edge Protection)**:
   > **Legacy Faster Whisper recovery configuration only**: Feeding a full recording—or even a `> 10s` chunk containing back-to-back restarts separated by a quick breath—into `faster-whisper` causes Whisper's 30-second sequence decoder to **silently deduplicate repeated phrases** and bridge Take 1's start onto Take 2's end via a `2.5s–10s` "stretched" word timestamp. For this legacy baseline, isolate short speech chunks (`<= 10.0s`) **before** transcribing, and **NEVER apply `lowpass=f=3500`** to the chunk-detection WAV, because `3.5–10 kHz` contains critical unvoiced sibilants and plosive releases (`/s/`, `/ts/`, `/sh/`, `/f/`, `/th/`, `/t/`, `/k/`, `/p/`) whose quiet tails will otherwise be sliced off early.

   - Compute the RMS dBFS envelope on a **high-pass-only full-band WAV** (`highpass=f=120` or `highpass=f=200`, **NO `lowpass=f=3500`**) at **`5 ms` sub-frame resolution**:
     - Detect active speech cores using the calibrated core threshold (`th_core = max(-51.0, min(-44.0, p5 + 17.5))` dBFS), bridge intra-clause micro-dips `<= 8–10 frames`, and keep speech chunks `dur >= 5 frames`.
     - **Recursive `<= 10.0s` Sub-Chunk Splitting**: Before running Whisper, recursively split any detected RMS speech chunk whose duration exceeds **`10.0s`** at its deepest internal `5 ms` RMS valley (`>= 80 ms` dip, at least `2.5s` from either chunk edge) so rapid back-to-back sentence restarts cannot share a single Whisper cross-attention window.
     - **Two-Threshold (`5 ms`) Hysteresis Edge Walk**: From every chunk's core `[start, end]`, **walk outward in `5 ms` steps** on the high-passed full-band waveform until RMS drops to the local room-noise floor (`th_floor = p5 + 3.0` dB, typically `-50` to `-54` dBFS) for at least `25 ms` (`5` consecutive `5 ms` windows), then round outward (`floor(t_start * src_fps)` for `src_in_frame`, `ceil(t_end * src_fps)` for `src_out_frame`).
   - **Windows CUDA DLL Injection (`transcribe.py` pattern) & Unbuffered Execution (`python -u`)**: Before importing `faster_whisper` on Windows, register `torch/lib` and `site-packages/nvidia/*/bin` via `os.add_dll_directory()` and `PATH` (matching `f:\GitHub\Small-Scripts\Programming\transcribe.py`) so `cublas64_12.dll` resolves on CUDA; report CUDA failure and use only an explicitly validated CUDA fallback; never silently use CPU inference. Always invoke long-running probing, Whisper transcription, and contact-sheet Python scripts with `python -u` (unbuffered stdout) so progress logs stream live.
   - Transcribe **each `<= 10.0s` RMS speech chunk individually as an isolated PCM slice** with `faster-whisper` (prefer **`medium.en` or `large-v3-turbo`** on CUDA `float16` for tight word alignment, falling back to `base.en` only if constrained; `word_timestamps=True`, `vad_filter=False`, `condition_on_previous_text=False`, `repetition_penalty=1.0`, `no_repeat_ngram_size=0` to reduce repeat suppression; not a guarantee), adding `0.25s` zero-silence padding before/after each chunk in memory and mapping returned word timestamps outward (`floor(word.start * src_fps)`, `ceil(word.end * src_fps)`).
   - **Short-Word Blip Guard**: Scan gaps (`< 40 frames`) between adjacent chunks for `2–5 frame` high-energy spikes (`> -35 dBFS`, such as crisp lead-ins like *"Still,"* or *"So,"*) and merge/preserve them so short words are never dropped.
   - **Ambient-Noise Hallucination Guard (Preserving Real Stutters)**: Flag any Whisper segment where `no_speech_prob > 0.60`, `avg_logprob < -1.0`, `compression_ratio > 2.4`, non-ASCII characters exceed `25%` (when `language="en"`), or a short chunk (`<= 4` words) has mean word probability `< 0.55`; only consider rejecting `>= 3x` consecutive n-gram loops when paired with low confidence (`avg_logprob < -0.85` or `no_speech_prob > 0.40`) so genuine on-camera stutters (`"couldn't couldn't"`, `"and that's and that's"`) stay in the word cache and get flagged/cut as retakes.
   - **Shared Pronunciation Fix Map (`*_whisper_fixes.json`)**: Auto-load any `*_whisper_fixes.json` co-located in the reference/B-roll library root (`<broll_dir>/`) when formatting `[MY EDIT SRT]` / transcripts so recurring series proper nouns normalize cleanly without breaking word alignment.
   - Cache baseline output separately and publish the compatible raw-source adapter to `<proj_dir>/03_Transcripts/whisper_words_cache.json`.

---

### Monologue take and playback review

Apply this review to Mode A and to the camera edit used by Mode B.

1. **Trace every recording restart.** Put the original recordings in recording order, including files omitted by the first pass. Compare the last spoken clause of each file with the opening of the next. Follow the same line through successive files until the speaker resumes new material. Record the source ranges for the selected and rejected attempts and the reason for the choice. Prefer a complete, fluent delivery that joins naturally to both neighboring sentences. A later take can fail again, and a file can end with unique usable words before the mistake. Check within-file restarts as well. Preserve deliberate repetition, jokes, ad-libs and the outro.
2. **Inspect both edges of every kept event against the raw recording.** Include the first and last spoken lines. Set the outgoing cut after the last audible consonant release. Set the incoming cut just before the first clean spoken sound, with a short lead and excess room tone removed. Verify both in the full-band raw handles and on the assembled or conformed audio. Extend the search beyond three frames if a syllable may continue. Measure the combined pause from release to onset and check it at normal speed. A recognizer can recover a word from context even when the edit cut off part of it.
3. **Audit the edit people will hear.** Reconstruct continuous dialogue from the current cutlist using the actual selected input, source ranges, track state and conform speed. Run independent Parakeet CUDA transcription across the whole edit in overlapping windows where language support permits; use verbatim ASR on disputed source and seam windows. Independently decode short windows straddling every join and each suspect passage inside a take. Decode the outgoing tail and incoming head separately when a seam window may have smoothed over a repeated start or invented a missing word. Include the first and last spoken lines. Compare both passes with the script, raw sidecars and source word JSON. Investigate repeated one-word starts such as “if”, abandoned clauses, missing words and meaning-changing substitutions such as “is” for “isn't”. Trace disagreements to the source audio. Compare complete clauses across each join. Flag missing short words, repeated or restarted phrases even with intervening words, clipped syllables, and abrupt changes of meaning. Use fresh speech and waveform evidence to inspect gaps in the aligned script, even when paragraph coverage is complete. Preserve a coherent on-camera rewrite after checking the source.
4. **Resolve individual flags before sign-off.** Keep one list of findings from the source review, acoustic scan, seam reel and continuous decode. Give each finding a disposition (fixed and rechecked, intentional and verified, or listening pending) with a short cue, source in/out, current edit timecode and evidence. Listen to flagged seams at normal speed and check both raw handles when the wording or onset is unclear. Keep uncertain words and low-confidence speech in the listening queue. A report of zero exact repeats or complete paragraph coverage is a diagnostic result. Full sign-off requires the current seam reel and continuous narration to be heard, with all findings resolved. If playback is unavailable, deliver the machine-reviewed cut with listening explicitly pending. Continue B-roll work if requested and carry that status forward.
5. **Tie every audit to the exact edit revision.** Record a fingerprint of the ordered source files, source in/out, record in/out, effective rates, and selected dialogue channels. After edits, regenerate the cutlist, captions, edited word anchors and playback from the same revision. Regenerate any requested interchange exports. Key decode caches by the fingerprint and segment audio identity. Never resume cached results solely by event index or count. Recheck changed spans and both neighboring joins, rerun continuous decoding for the current revision (reuse only sample-identical windows), and regenerate the edited timecodes for every open item. Record who listened, the revision, and the number of clips and joins covered. When using Resolve, apply the [conformed narration verification](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#conformed-narration-verification) before delivery.
6. **Mandatory LLM full-output QA gate.** Never rely solely on heuristic `retake_clusters`, `tail_overlap_flags`, or Parakeet planned-vs-heard scores. Before finalizing Resolve assembly, downstream motion graphics, or final renders, run the full end-to-end LLM review over `edited_timeline.srt`, the chosen script (`low_recall_flag: true` must be explained), `rejected_takes`, `paragraph_repeat_flags`, and any rendered `.srt` diff per [OTIO_Shared_Speech_Editing_Engine.md §5b](OTIO_Shared_Speech_Editing_Engine.md#5b-mandatory-llm-full-output-qa-gate).

### PHASE 2: SCRIPT-ANCHORED TAKE SELECTION, PADDING & `[MY EDIT SRT]`

1. **Retake & False-Start Pruning (Chronological Winner, Sidecar Cross-Diff & Acoustic Anomaly Scan)**:
   - Generate stable take/word IDs and globally align chronological candidates against `* - monologue.txt` using the shared engine. Select IDs, not timestamps; preserve unique speech and record reasons.
   - Whenever a sentence or phrase is attempted multiple times (aborted earlier `.mkv` takes or mid-take restarts after a stumble), discard rejected attempts and select the complete, fluent delivery that joins naturally to its neighbors, even if it occurred earlier. Preserve unique usable speech leading into a rejected attempt.
   - **Prefer the selected take from its first clean spoken word.** When a clean restart covers the full sentence or clause, keep its whole delivery. Compare both attempts to find the earliest complete phrase the selected take replaces. Cut the earlier clip after its last unique usable words and before the overlapping phrase begins, even if the first attempt only goes wrong later. Avoid carrying the earlier opening into the middle of the clean take. Leave a short lead-in before the first word and trim excess recording silence.
   - If the clean take starts partway through the thought, or its own opening has a false start, keep any earlier unique words needed for meaning and join at the earliest verified clean phrase boundary. Check the raw handles and play or decode the edited join to verify the opening word is intact and each spoken phrase occurs once. Recheck both neighboring joins if the cut point moves.
   - **Mandatory Raw Sidecar `.srt` Cross-Diff (Whenever `*-Rec.srt` Exists)**: While sidecar `.srt` timestamps must never be used directly as frame cut points, you **MUST** programmatically compare aligned `15s` windows of `*-Rec.srt` against `whisper_words_cache.json`. Flag any window where `*-Rec.srt` contains repeated 2+ word prefixes/clauses or `>= 3` extra words relative to Whisper as a **Whisper-deduplicated retake cluster** requiring sub-valley splitting and `.wav` inspection.
   - **Acoustic-vs-Transcript Anomaly Scanner (Stretched Words & Ghost Speech)**:
     - **Stretched-Word Guard**: Flag every Whisper word inside any candidate kept span with **`word_dur = (w.end - w.start) > 1.25s`** (or **`> 0.90s`** on short function words `<= 4` chars: `a`, `an`, `the`, `to`, `in`, `at`, `and`, `but`, `for`, `of`, `he`, `she`, `it`). Stretched words are the signature artifact of Whisper bridging across a swallowed retake.
     - **Ghost-Speech Island Guard**: Build a `5 ms` active-speech mask (`rms_db > th_core` sustained for `>= 120 ms`) inside every candidate kept span and subtract the intervals of non-stretched Whisper words (`word_dur <= 1.25s`, padded `±80 ms`). Flag any uncovered active-speech island **`>= 180 ms`** (**"ghost speech"** — untranscribed false starts, coughs, or collapsed repeats on the waveform).
   - **Proper-Noun / Phonetic Prefix Retake Guard**: Compare adjacent kept chunks within a `<= 4`-chunk window using normalized word/consonant prefixes (to catch Whisper phonetic drift on proper nouns, e.g., *Vassago* $\rightarrow$ *Vasago/Visago/the sago*, *Lashana* $\rightarrow$ *LaShawna/LaShawn*) so aborted partial starts (`similarity >= 0.70` against a longer subsequent chunk) are reliably pruned.
   - **Cross-Event Tail-vs-Head Overlap & Dangling-Tail Guard**: For every consecutive pair `(E_i, E_{i+1})`, normalize the final `1–15` words of `E_i` and the opening `1–15` words of `E_{i+1}`. Investigate any suspected leaked aborted restart where `E_i` ends with `1+` words repeating the opening prefix of `E_{i+1}` (including single dangling starters like `"maybe"`, `"because"`, `"so"`, `"and"`, `"now"`, or any `>= 2`-word fuzzy overlap `>= 0.70`), or where `E_i` ends on an incomplete/dangling clause rather than finishing a script sentence or clause. Only after confirming an unintended restart, refine `E_i` to a safe aligned acoustic boundary before it; preserve deliberate repetition.
   - **Numbered Acoustic Burst Map for `.wav` Retake Cuts & Seed-to-Valley Splits**:
     - **NEVER place `t_in` or `t_out` inside a retake/anomaly cluster using distorted Whisper word timestamps** (which causes off-by-one take cuts or leaks the tail of Take 1).
     - Export every flagged retake/anomaly window as a `.wav`, segment it at every internal `5 ms` RMS valley (`>= 100 ms` below `th_core` or `>= 12 dB` local dip), print a **Numbered Acoustic Burst Map** (`Burst #1: wav +0.00..+1.82s -> src 663.50..665.32s | Burst #2: ...`), listen via `read_file`, and select kept speech **strictly by exact `Burst #K` valley bounds**.
     - For mid-burst surgical splits (gap `<= 8 frames`), treat Whisper word `start_sec`/`end_sec` strictly as a `±150 ms` (`±4 frame`) search seed snapped to the **deepest local `5 ms` full-band RMS valley** (never force `post_roll = 0` / `pin_out = True` blindly onto raw Whisper `end_frame`).
   - Keep fluent unscripted improv and the outro by default; preserve unique material unless explicitly instructed otherwise.

2. **Tight Jump-Cut Seam Pacing, Natural Mid-Take Preservation, Valley-Seeking Padding & Seam/Full Audio Audit**:
   - **Natural Mid-Take Pause Preservation (`<= 1.2s`, overridden by tighter project pacing):** Coalesce adjacent kept chunks when raw silence between them is **`<= 29 frames` (`<= 1.20s` at `24 fps`)**—provided **zero** dropped retakes, stumbles, or ghost-speech bursts sit between them—so natural mid-take pauses stay intact without micro-cuts. However, per [shared presenter pacing](OTIO_Shared_Speech_Editing_Engine.md#presenter-pacing-from-natural-delivery), measured speaker cadence or a tighter project pause cap (e.g. `0.65 s`) supersedes `1.20 s` when tighter pacing is requested, and internal pause detection **must cross-check ASR word gaps against 5 ms RMS** so brief breaths or mic clicks do not mask multi-second dead air. Focus trimming aggressively on **cut seams** where dead air sits between takes.
   - Apply [shared presenter pacing](OTIO_Shared_Speech_Editing_Engine.md#presenter-pacing-from-natural-delivery) at every join. Check both rushed cuts and excess silence.
     - Set both edges from verified acoustic onsets and releases before adding padding. Trim excess head and tail room tone against the combined pause budget. When a release needs more room, recover the time from actual silence, including at the next clip head. Preserve the first clean incoming sound and the full outgoing word.
     - When a kept chunk borders a dropped take, inspect the local full-band signal to find the gap between the last kept release and the next rejected onset, or between the rejected release and the next kept onset. Preserve the whole clean sound and verify rejected speech remains outside the cut. Review uncertain boundaries in playback.
   - **Automated Post-Compile Boundary Energy Guard**: Programmatically inspect the full-band RMS in the **`3 frames` immediately outside every cut** (`[src_in - 3, src_in]` and `[src_out, src_out + 3]`): if any outside frame exceeds `th_floor + 6.0 dB` (and is not within `2 frames` of a rejected take's onset), walk `src_in` / `src_out` outward to the local acoustic minimum or flag that event for `.wav` boundary listening. Keep straight frame-boundary cuts on `A5`/`A6` (no audio micro-fades or crossfades).
   - **Mandatory Seam-Audit Reel (`seam_audit.mp3`) & End-to-End Master Audio Listen (`~90s` Chunks)**:
     - Export a dedicated **`scratch/seam_audit.mp3`** concatenating **`2.5s` before $\rightarrow$ `2.5s` after every cut seam** (separated by a short tone/marker) so any repeated tail word or dead-air gap across a cut jumps out immediately.
     - Concatenate the compiled Mode A `events[]` from the constant-gain WAV into sequential **`~90s` mono `.mp3` review files** (`scratch/assembled_audit_01.mp3` .. `NN.mp3`) alongside a printed timeline-to-event index map (`00:00..01:30 -> EV01..EV05`, etc.).
     - Listen through the seam reel and all current master chunks end-to-end when playback is available. Resolve or flag each suspected repeat, missing or clipped word, broken clause, and awkward pause using the monologue review above. Carry any pending listening into Mode B and the delivery report.
     - **Spoken-Slip Callout (No Franken-Splicing)**: During end-to-end audio listening, log any fluent on-camera word inversion or accidental flip (e.g., saying `"did reject"` instead of `"didn't reject"`) with exact source `.mkv` timestamp and edited timeline `MM:SS` in a dedicated **`Spoken Slips / Optional Re-Record Callouts`** section of `edit_report.md`—without Franken-splicing syllables—so the creator can decide whether to spot-fix or re-record.
   - Output:
     - Human-readable cut report (`<proj_dir>/04_Timelines/Assembly/edit_report.md`) listing every kept event (`src_in..src_out`, `rec_in..rec_out`, text), every dropped retake/stumble, and any spoken-slip callouts, plus `<proj_dir>/03_Transcripts/<stem>_cutlist.json`.
     - **`[MY EDIT SRT]`** (`<proj_dir>/03_Transcripts/<stem>_edited_timeline.srt`) formatted cleanly at timeline `00:00:00,000 --> end` using target timeline FPS (R).

---

### PHASE 3 (MODE B ONLY): `v7` CLAUSE-SAFE, BLEED-VERIFIED B-ROLL SPOTTING & ZERO-SHIFT COMPILATION

Apply the [cue-list and source-scouting rules](OTIO_FCPXML_B_Roll_Spotting_Pipeline.md#cue-list-and-source-scouting) before selecting footage. Validate the canonical plan before assembly. Use the [delivery workflow](OTIO_Shared_Speech_Editing_Engine.md#delivery-workflow) to decide whether an interchange export is needed.

Follow the **`v7` Clause-Safe, Bleed-Verified Spotting Rules** (matching `OTIO_FCPXML_B_Roll_Spotting_Pipeline.md`):
1. **Clause-Safe Atomization, Breath-Pause Snapping & Pacing Tiers (`2.0s–22.0s`, NO Uniform `~8s` Pre-Slicing)**:
   - Cover **100% of `[MY EDIT SRT]`** (`0..total_edited_frames`) with zero gaps. **Never** pre-slice into uniform `~7–9s` boxes and **never** cut mid-noun-phrase on arbitrary `.srt` line wraps.
   - Build `atoms.json` strictly on **sentence boundaries (`.`, `?`, `!`)**, **explicit named-title list items** (cutting one matching shot per spoken film/episode title in rapid montages), **major clause breaks (`, but`, `, because`, `, while`, `, except`, `;`, `—`) where both sides are `>= 2.2s`**, AND a **forced hard CTA / Outro atom split** at the exact onset of any closing sign-off/CTA in the final `~25s` (e.g., *"thanks for watching"*, *"that's it for today"*, *"make sure to subscribe"*, *"see you in the next video"*, *"let me know in the comments"*, or spoken audio continuing past the final sentence of `* - monologue.txt`) even if Whisper dropped punctuation before it, snapping cuts to Mode A `events[]` boundaries (`±8f`) or local vocal pause midpoints.
   - Group contiguous atoms (`start_atom_idx..end_atom_idx`) by discourse + `*Guideline*.txt`: **`2.0s–5.5s`** brisk receipts / named-title montages, **`5.5s–11.5s`** standard analytical flow (target median `6.5s–10.5s`), and **`12.0s–22.0s`** deliberate sustained scene holds (`<= 22.0s` cap unless guideline overrides, reserved strictly for continuous onscreen dramatic scenes).
2. **Chronological LLM-First 2-Tier Spotting, Full-Span Bleed Audit, Credit Ceilings & Selective Visual Check**:
   - **NEVER select or shift B-roll scenes programmatically**. For `<= 25 min` timelines, spot **single-threaded chronologically** from `00:00` to `end` maintaining a live `used_ranges` map so cross-batch overlaps never happen (use sequence-sharded batches + `conflict_audit.py` only on `> 25 min` timelines).
   - **Mandatory Full-Span `[src_in, src_out]` Subtitle Bleed Audit**: Print and inspect **every subtitle overlapping `[src_in - 1.5s, src_out + 0.5s]`** for every cue so `src_out` never holds past the end of a scene into an unrelated location, gag, or tonal clash.
   - **Compile-Time Pre-Credit / Pre-Fade-Out Ceilings + Late-Cue Force-Check**: Load `<broll_dir>/episode_ceilings.json` (if present alongside the reference library) and assert `src_out_s <= ceiling` at compile time so zero cues bleed into end cards, credits, or fade-to-black. For any episode without a recorded ceiling yet, force-flag **every cue ending within the final `150s` of `dur_ms`** for contact-sheet visual verification (even if `dur_s <= 10.0s`), and save newly verified animation ceilings back into `<broll_dir>/episode_ceilings.json`.
   - **Selective Visual Contact-Sheet Check & Windows PIL Lock Safety**: Keep `< 10.0s` dialogue-locked cues text-only (unless within a ceilingless episode's final `150s`), and automatically extract `4`-frame horizontal strips (`start+0.3s`, `35%`, `70%`, `end-0.3s` at `320px` width, `8–10` cues per composite `.jpg`, running `python -u`) for **(a) silent/sparse `[Visual Receipt]` cues (`<= 1` subtitle in `[src_in, src_out]`, e.g., texting, prop breaks, anatomy/costume details, action)**, **(b) all sustained holds `> 10.0s`**, **(c) any cue crossing a `>= 4.5s` subtitle gap**, and **(d) late cues ending within `150s` of `dur_ms` when no ceiling is cached**. In Python contact-sheet builders, always open temp images via `with Image.open(tmp) as im: imgs.append(im.copy())` before `tmp.unlink()` to prevent Windows `WinError 32` file locks. Inspect via `read_file` and trim/re-pick any clip that misses the visual beat or bleeds across a scene cut/fade/credits.
3. **Zero-Overlap, Zero-Shift Compilation & Resolve `.drt` Rules**:
   - Compile with **100% LLM coverage, `0` overlaps (`> 0.05s`), `0` OOB, `0` credit/fade bleeds (`src_out_s <= ceiling`), `0` shifting, `0` unapproved-source clips, documented cue fallbacks**, native source endpoint derived from record duration and actual source timebase at 1.0 playback speed, `min_dur >= 1.8s`, `max_dur <= 22.0s`, median `6.5s–11.0s`, `>= 10%` `< 5.5s`, `>= 10%` `>= 12.0s`, and `std_dev >= 3.0s`.
   - Whenever building directly inside DaVinci Resolve Studio (`.drt` template import, post-activation `TargetDir`, dynamic `embedded_audio_channels` `SetAudioMapping` with `0` commentary spill, batching, markers, verification, and save), delegate cleanly to **`DaVinci Resolve/DVR_Timeline_Assembly_From_Plan.md`** (**Mode 1 — Full Checkerboard B-Roll** on both `-top` and `-bot`, or **Mode 3 — Monologue-Only A-Roll** with Camera enabled).
4. **Deliverables & `00:00:00:00`-Based Marker EDLs**:
   - Write the 5-column Markdown spotting sheet (`<proj_dir>/04_Timelines/B-Roll/<stem>_broll_spotting_sheet.md`) with tags `[Pure B-Roll]`, `[Visual Receipt]`, `[Optional Audio Punch-In]`, and `[Split-Screen / Juxtaposition]`.
   - Read and follow [the SEO Shorts chapter-marker prompt](../SEO/EDL_Shorts_Chapter_Markers.md) in timeline mode to emit chapter markers (`<proj_dir>/04_Timelines/Markers/<stem>_chapter_markers.edl`) using **`00:00:00:00`-based timecodes** matching `.otio` and `1. Assembly <rate> <HDR-or-SDR>.drt` (`start=0`). **Conditional Closing `Outro` Rule:** Inspect the final `~25s` of `[MY EDIT SRT]` (and whether spoken audio continues past the final sentence of `* - monologue.txt`) for a spoken CTA/sign-off (`"thanks for watching"`, `"that's it for today"`, `"make sure to subscribe"`, `"see you in the next video"`, `"let me know in the comments"`, sponsor/membership plug); **if detected**, emit a closing **`Outro`** marker snapped cleanly to that CTA's Mode B cut boundary (`rec_in`); **if absent**, never fabricate a dummy `Outro` chapter on the final essay line or last frame—end cleanly on the last content chapter. When inserting markers into Resolve via script, compute `tc_offset` dynamically against `tl.GetStartFrame()` (convert using known source and target origins) so both hour-0 and hour-1 timelines snap with `unsnapped=[]`.

---

### PHASE 4: REQUESTED INTERCHANGE EXPORTS (`.otio`, `.edl` & FCP7 `xmeml v5` `.xml`)

> **Canonical cutlist rule (no hand edits):** Any change to a cutlist — retimes, removals, text fixes — MUST flow through engine commands (`apply-decisions`, `refine-seams`, or `rewrite-cutlist`) that recompute record intervals and the revision fingerprint. Never hand-edit `rec_in`/`rec_out` or any cutlist field in a text editor or ad-hoc script; exporters reject cutlists whose record fields disagree with the canonical record-rate clock.
>
> **Export gate:** An export is not complete until `verify-export` (read-back of the written `.otio`/`.edl`/`.xml` against the cutlist, including media availability) passes. `export` runs this gate automatically and fails loudly; run `verify-export` again manually after any out-of-band change.

Run format-specific compilation only for the requested handoff or archive. For direct Resolve delivery, assemble the validated canonical plan and apply the live readback checks.

1. **Frame-Rate & Timecode Precision (S to R)**
   - Bind the sequence to R. Encode nominal timebase and fractional flag per format. Use verified sequence origin, DF mode and source TC.
   - Compute source `in`/`out` frames using each source file's exact `src_fps` (`round(sec * 24000 / 1001)` for `23.976` MKVs, `round(sec * 24)` for `24.000` B-roll MP4s) so long takes never drift.
   - Derive destination frames from elapsed source time at native speed using the shared rational timing contract. Never equate native and record frame counts at different rates.

2. **CMX 3600 `.edl` Export (`<proj_dir>/04_Timelines/Assembly/<stem>.edl`)**:
   - Emit `TITLE:` and `FCM: NON-DROP FRAME`.
   - Use sequential 3-digit event numbers (`001..N`), `AX` reel ID, `B` (Video + Audio) track code, `C` straight cut (or `D 006` if dissolves are requested), `00:00:00:00`-based source TC (`frames_to_tc(frame, R)`), `01:00:00:00`-based continuous record TC, plus `* FROM CLIP NAME:` and `* SOURCE FILE:` comment lines.

3. **Requested OpenTimelineIO export (Resolve_OTIO v1.0).** Use `04_Timelines/Assembly/<stem>.otio` for Mode A or `04_Timelines/B-Roll/<stem>_broll.otio` for Mode B.
   - For an interchange handoff to Resolve, use native `Resolve_OTIO v1.0` to carry channel mapping, links and track visibility. Prefer it over FCP7 XML for multichannel sources and OBS channel mapping.
   - **Track & Channel Schema (`Resolve_OTIO`)**:
     - Root: `"OTIO_SCHEMA": "Timeline.1"`, `"metadata": {"Resolve_OTIO": {"Resolve OTIO Meta Version": "1.0"}}`, `"global_start_time": RationalTime(0.0, float(R))`.
     - `ExternalReference.1`: set `"target_url"` to the exact Windows path, `"available_range"` duration/rate (`24000.0/1001.0` for `23.976` OBS MKVs; `24.0` for `24.000` MP4s), and encode `Clip.2` `"source_range"` using correctly converted elapsed time in the tested Resolve adapter convention, not native frame values relabeled at 24.
     - Insert explicit `"Gap.1"` items whenever a track has non-contiguous checkerboard cuts (`rec_in > cursor`). Assign matching `"Link Group ID"` ints across linked `Video` and `Audio` `Clip.2` items.
     - **Mode A Track Layout (`<stem>.otio`: `V1`, `A1–A6`)**:
       - `Video 1` (`"enabled": true`): Camera A-roll (`events[]`).
       - `Audio 1`–`Audio 4`: Empty `"Mono"` spacer tracks (`"children": []`).
       - `Audio 5`: Centered mono from the verified project input, linked to the camera video. Encode the selected stream and channel as `Source Track ID` and `Source Channel ID`.
       - `Audio 6`: Optional second verified input, centered independently and linked to the camera video where used. Leave the track empty if no second input is selected.
     - **Mode B Track Layout (`<stem>_broll.otio`: `V1–V5`, `A1–A6`)**:
       - `Video 1` (`"enabled": true`) / `Audio 1` (`"enabled": true`, `"Audio Type": "5.1"`): Odd B-Roll cuts (`1, 3, 5...`), `Channels`: `[{"Source Channel ID": c, "Source Track ID": 0} for c in range(6)]` for 5.1 sources (or `[0, 1]` + `"Audio Type": "Stereo"` / `[0]` + `"Mono"` matching `ffprobe`).
       - `Video 2` (`"enabled": true`) / `Audio 2` (`"enabled": true`, `"Audio Type": "5.1"`): Even B-Roll cuts (`2, 4, 6...`), alternating checkerboard with **100% continuous `0..total_edited_frames` coverage** (`0` black frames), unmuted (`0 dB`).
       - `Video 3`: Optional slides at their planned ranges. Keep `Video 4` as an empty spacer and place camera A-roll on `Video 5` with `enabled=false` for standalone OTIO playback. When conforming into the imported HDR template, preserve its V5 state on both live timelines.
       - `Audio 3`: Optional silent slide audio if it was paired in the plan. Keep `Audio 4` empty.
       - `Audio 5`: Centered mono from the verified project input, linked to the camera video. Encode the selected stream and channel as `Source Track ID` and `Source Channel ID`.
       - `Audio 6`: Optional second verified input, centered independently and linked to the camera video where used. Leave the track empty if no second input is selected.

4. **Companion FCP7 `xmeml version="5"` `.xml` Export (`<proj_dir>/04_Timelines/Assembly/<stem>.xml` / `04_Timelines/B-Roll/<stem>_broll.xml`)**:
   - Also emit companion `.xml` for non-OTIO NLEs, encoding paths as RFC URIs (`file://localhost/F:/...` with drive colon unescaped and spaces URL-encoded) and the probed `<audio><channelcount>…</channelcount></audio>` on each OBS MKV.
   - **Critical Bottom-of-Track Placement:** Append `<enabled>TRUE|FALSE</enabled>` and `<locked>FALSE</locked>` at the **END** of every `<track>` (after all `<clipitem>` elements). Placing `<enabled>` before `<clipitem>` causes Resolve to import every track disabled (`enabled=False`).
   - Encode the selected one-based embedded channel indices for A5 and optional A6. Link vocal clips to V5 in Mode B and V1 in Mode A. Use OTIO to preserve the original audio layout in Resolve.

---

### PHASE 5: OFFLINE VALIDATION GATE & IMPORT INSTRUCTIONS

0. **Verification-Status Block (always present)**: `edit_report.md` carries a `## Verification Status` block regenerated from the cutlist `verification` key on every export: which independent ASR actually ran (e.g., Parakeet TDT v3), what was verified, and what was skipped with reasons marked PENDING. A deliverable whose verification block shows pending items is reported to the user as such — never as final.

Verify the canonical plan and apply format-specific checks to the interchange files produced:
1. **EDL & Marker Integrity**: Valid CMX 3600 syntax, sequential `001..N`, `rec_out[i] == rec_in[i+1]`, `src_in < src_out <= total_src_frames`, valid `HH:MM:SS:FF` frames (`< nominal(R)`), elapsed-time consistency under the shared mixed-rate contract (not equal native frame counts), and (when chapter markers exist) `00:00:00:00`-based `<stem>_chapter_markers.edl` whose cut frames snap cleanly (`unsnapped == []`). Conditionally verify the closing **`Outro`** marker: if a CTA/sign-off is detected in the last `~25s` of `[MY EDIT SRT]` (or after the final script sentence), assert the final marker is an `Outro` marker snapped to its cut boundary; if none exists, explicitly print `Outro CTA: none detected (no Outro marker expected)` (never fail for omitting a non-existent outro).
2. **OTIO, Credit-Ceiling & XML Integrity**:
   - Verify the selected dialogue channels, existing media paths and source bounds. For Mode B, verify that real source footage alone alternates on V1/V2 for every frame, audio matches A1/A2 source and record ranges, slides occupy V3, and V5 camera is disabled. Respect the source credit ceilings.
   - Verify XML track flags, probed channel counts, selected embedded indices, symmetric links, and valid media paths.
   - When Resolve assembly is requested, verify the canonical plan and read back the actual conform. Validate any interchange export that was requested. For Mode B, follow the [full checkerboard Resolve delivery](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#full-checkerboard-resolve-delivery) for the saved `-top` and `-bot` pair. Carry the approved monologue trims, verified input routing, and identical linked V1/V2–A1/A2 checkerboard into both. Preserve the imported `1. Assembly <rate> <HDR-or-SDR>` track settings and Fairlight mixer on both timelines. Keep offline source-channel mapping separate from the destination track format. Match clip source and record ranges, linked audio, track placement and the exact final frame.
3. **Anti-Retake, Acoustic-Transcript Invariant, Seam-Silence & Script-Recall Gate (Investigate Every Flag)**:
   - Use these thresholds to locate passages for inspection, not as automatic speech deletion criteria. Verified intentional exceptions are allowed; unresolved findings must be reported. Record the outcome of every flagged passage in the monologue review above.
   - **Stretched-word diagnostic**: No kept event in `cutlist.json` contains a word with `word_dur > 1.25s` (or `> 0.90s` on `<= 4`-char function words).
   - **Ghost-speech diagnostic**: No kept event contains `>= 180 ms` of active waveform speech (`rms_db > th_core` for `>= 120 ms`) uncovered by non-stretched Whisper words (`±80 ms` pad).
   - **Cross-event overlap / dangling-tail diagnostic**: For every consecutive pair `(E_i, E_{i+1})`, zero `1–15`-word suffix-prefix overlaps (including dangling starter words `"maybe"`, `"because"`, `"so"`, `"and"`, `"now"`, or `>= 2`-word fuzzy overlap `>= 0.70`) and zero dangling incomplete-clause tails.
   - Apply [shared presenter pacing](OTIO_Shared_Speech_Editing_Engine.md#presenter-pacing-from-natural-delivery) at every join. Check both rushed cuts and excess silence.
   - **Stutter / sparse-cue diagnostic**: `[MY EDIT SRT]` contains zero unscripted adjacent duplicate words or repeated 2–5 word phrases within `<= 6` words (unless verbatim in `* - monologue.txt`), and zero cues `>= 5.0s` with `< 1.2 words/sec`.
   - **Sentence-by-Sentence Script Comparison**: Flag sentences below 75% content-word recall. Check clause continuity and meaningful omissions even above that threshold. Compare against independently decoded edited audio. Captions generated from the cutlist are a deliverable and cannot verify the speech carried by that cutlist.

For an offline interchange handoff, include the applicable **DaVinci Resolve Import Instructions**:
1. Set Project Settings $\rightarrow$ Master Settings to **`1920x1080` / `R` fps** (matching timeline rate).
2. **File $\rightarrow$ Import $\rightarrow$ Timeline...** (`Ctrl+Shift+I`) $\rightarrow$ select **`04_Timelines/Assembly/<stem>.otio`** (Mode A) or **`04_Timelines/B-Roll/<stem>_broll.otio`** (Mode B) with *"Automatically import source clips into media pool"* checked (or select `.edl` with *Conform Options $\rightarrow$ Assist using reel names from Source clip filename* for single-track conforms).
3. Check the selected vocal inputs in Fairlight. In Mode B, toggle V5 for presenter cut-ins and V3 for slides.
