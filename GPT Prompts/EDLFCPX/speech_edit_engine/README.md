# speech_edit_engine

Persistent local speech editing, mixed-rate timing, verification, and `Resolve_OTIO v1.0` / CMX 3600 `.edl` / FCP7 `xmeml v5` `.xml` export engine implementing [OTIO_Shared_Speech_Editing_Engine.md](../../GPT%20Prompts/EDLFCPX/OTIO_Shared_Speech_Editing_Engine.md) and [OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md](../../GPT%20Prompts/EDLFCPX/OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md).

## Mixed-rate workflow

Follow the [runtime timing contract](../../GPT%20Prompts/EDLFCPX/OTIO_Frame_Rate_Contract.md). New edits inherit both clocks independently from primary A-roll. Choose --primary-source-id or set primary_source_id in evidence. Otherwise the source with the longest total retained presenter duration wins, with ties resolved by first retained appearance. Override only the intended clock with --record-fps or --output-fps. To change both specify both flags. Export writes <stem>_delivery.json for the Resolve render job. Existing cutlists retain their saved rates. Use exact fractions such as 60000/1001. Do not substitute 60 for a fractional rate.

```powershell
python -m speech_edit_engine apply-decisions --candidates take_candidates.json --decisions decisions.json --evidence speech_evidence.json --out cut.json
# Alternatively create a new revision from existing native selects
python -m speech_edit_engine reconform --cutlist cut24.json --record-fps 60 --out new60.json
# Verify a full-length delivery
python -m speech_edit_engine check-render --input master.mov --cutlist cut.json
python -B -m unittest discover -s tests
```

After reconform regenerate downstream artifacts and audit again. Use a fresh project directory or stem to separate old exports. Check the returned output paths and unsupported statuses before importing files. The default B-roll minimum is 11/6 seconds. Use either --min-seconds or --min-frames. Supply native src_fps, path, total_frames and dur_ms per episode. A batch item may supply an exclusive scene_out in native frames to allow a forward dark-frame repair within that shot. Without a known scene limit leave dim cues for review.

The CFR probe decodes video frames and checks presentation spacing. Expect a longer probe on large sources. VFR, discontinuities and non-unit speed require a verified intermediate for this workflow. OTIO remains available when legacy interchange cannot express an exact rate. XML uses the Resolve FCP7 dialect. For v2 edits CMX is skipped for mixed rates, rates above 60 nominal or more than 999 events.

## Installation

```powershell
pip install --no-build-isolation --no-deps -e F:\GitHub\Small-Scripts\Programming\speech_edit_engine
```

## CLI Subcommands (`speech-edit` / `python -m speech_edit_engine`)

- `smoke-test`: Run CUDA smoke tests on `deepdml/faster-whisper-large-v3-turbo-ct2` (`float16`) and `nvidia/parakeet-tdt-0.6b-v3` (`float32`), plus CrisperWhisper/Nyra local cache & license status check.
- `probe`: Probe media files (`ffprobe` + `ffmpeg astats`), PTS offsets, content fingerprint, and 1-based embedded Resolve audio channel indices (`select_recommended_vocal_input` prefers 6-track OBS Track 6 raw / ch 11 -> Track 5 fallback -> 1-track Track 1).
- `extract`: Constant-gain 16 kHz mono WAV extraction (`pan=mono|c0=c<ch>,volume=<gain>dB`) + native-rate high-passed full-band WAV (no `lowpass=f=3500`, no `loudnorm`/`dynaudnorm`).
- `transcribe`: RMS-chunked (`<= 10.0s`) CUDA Faster Whisper transcription emitting `speech_evidence.json` and backwards-compatible `whisper_words_cache.json`.
- `align`: Monotonic ordered sequence alignment (`_ordered_token_similarity`, immune to `token_set_ratio` subset inflation) against `*monologue*.txt`; emits `low_recall_flag` and a `stderr` warning whenever recall drops below 75%.
- `propose-takes`: Chronological retake clustering, `*-Rec.srt` 15s-window cross-diff, stretched-word guard, ghost-speech island scan, empty-SRT/outro/stacked-word hallucination detection, `100`-word tail-vs-head overlap & `k=1` stutter detection, multi-take `paragraph_repeat_flags` detection (`detect_paragraph_repeats`, up to 30-take span gap), and monotonic `source_id` order validation. Surfaces `low_recall_flag` warning if aligned script recall is low.
- `apply-decisions`: Apply explicit take keep/reject decisions into a canonical mixed-rate cutlist (`<stem>_cutlist.json`) without silently deleting unexplained speech.
- `refine-seams`: 5 ms full-band RMS waveform-anchored seam refinement (`4f` pre-roll, `4f` mid-sentence / `6f` sentence-end post-roll), `<= 29f` (`1.20s`) mid-take coalescing (including negative-gap handle overlaps), valley-seeking drop bounds, and 3-frame outside-boundary energy guard.
- `reconstruct-dialogue`: Continuous edited dialogue WAV, `seam_audit.mp3` (2.5s pre/post with tone marker), and `~90s` review chunks.
- `audit`: Structural invariant checks, independent Parakeet TDT v3 CUDA verification (ordered `fuzz.ratio`), and `audit_timeline_items()` live-timeline verification (`0` gaps, `0` hallucinations, `0` cross-clip repeats, `0` boundary stutters).
- `export`: Regenerates `Resolve_OTIO v1.0` `.otio`, CMX 3600 `.edl`, FCP7 `xmeml v5` `.xml` (with `<enabled>`/`<locked>` at track bottom), `edited_words.json`, `*_edited_timeline.srt`, and `edit_report.md` from one revision fingerprint.
- `scenes`: Reusable PySceneDetect shot-boundary extractor.
- `broll-mine`: Mine a curated B-roll batch definition (`[{anchor, episode_code, src_in_sec, narration, justification}]`) into validated, deduped cue records against the record clock (`edited_words.json`) and an episode B-roll library index; validates episode duration + end-card ceilings, drops record-overlap clashes.
- `broll-qa`: Extract 4-frame visual-QA strips for every plan cue and report dark/black-frame cues (mean-luma gate).
- `broll-fix`: Shift a dark cue's source window to the brightest same-length sub-window (record span unchanged).
- `broll-export`: Export the B-roll intercut `Resolve_OTIO v1.0` `.otio` + FCP7 `.xml`, run the frame-exact read-back gate, and render the Markdown spotting sheet (with optional editorial appraisal brief + contact sheets).
- `broll-pipeline`: `mine -> QA -> fix -> export -> gate -> spotting sheet` in one pass.

### B-roll intercut workflow

Canonical how-to and input template live in the pipeline-spec folder:
[`GPT Prompts/EDLFCPX/BROLL_PIPELINE_USAGE.md`](../../GPT%20Prompts/EDLFCPX/BROLL_PIPELINE_USAGE.md)
and [`GPT Prompts/EDLFCPX/broll_batch_template.json`](../../GPT%20Prompts/EDLFCPX/broll_batch_template.json).

The B-roll pass layers episode cutaways over a talking-head assembly without ever hiding the
presenter (Option B intercut: a receipt at every episode-citation / key beat). Bind the plan to the current cutlist revision. Source ranges use native frames and record ranges use the project clock.

```powershell
# one-shot: mine a batch, QA/fix dark frames, export OTIO+XML, gate, render spotting sheet
speech-edit broll-pipeline --batch batch.json --edited-words 03_Transcripts/edited_words.json `
  --library-index library_index.json --cutlist cutlist.json --project-dir . --stem <Stem> `
  --ceilings episode_ceilings.json
```

Or stepwise with `broll-mine` / `broll-qa` / `broll-fix` / `broll-export`. The library index maps
`episode_code -> {path, dur_ms, src_fps, ...}`; ceilings map `episode_code -> end-card seconds`.
`broll-export` resolves relocated media (a moved project root no longer breaks export). The
read-back gate (`gate_broll_export`) cross-checks every cue frame-exact against the plan and the
XML track flags, returning ALL GREEN or the failing cue list. Pass `protected_regions`
(`mine_broll_cues` / `broll-pipeline`) as record-frame spans that must stay on camera (e.g. a CTA);
anchored candidates overlapping them are dropped and reported under `dropped_protected`.

## Backend Activation Status

- **Faster Whisper (`deepdml/faster-whisper-large-v3-turbo-ct2`, CUDA `float16`)**: Active production baseline (verified on RTX 4070 SUPER).
- **Parakeet TDT v3 (`nvidia/parakeet-tdt-0.6b-v3`, CUDA `float32`, Transformers 5.22.2)**: Active independent verification ASR (verified on RTX 4070 SUPER, `local_files_only=True`).
- **CrisperWhisper (`nyralabs/CrisperWhisper2.0_large` + `nyralabs/nyra_forced_aligner_en`)**: Pending — Python packages (`crisperwhisper 2.1.0`, `nyra-forced-aligner 0.3.2`) are installed, but HF model weights are not cached locally and `CrisperWhisper2.0_large` carries a non-commercial research license.

## Resolve delivery and speech review

Follow [the shared delivery contract](../../GPT%20Prompts/EDLFCPX/OTIO_Resolve_Interoperability.md).
The standard presenter OTIO uses V5/A5. Set `presenter_video_track` to 1 in the cutlist for legacy V1. XML paths remain RFC encoded.
For an existing OTIO, run `python -m speech_edit_engine.resolve_otio draft.otio --output ready.otio` and validate with `python -m speech_edit_engine.resolve_otio ready.otio --pool pool.json`. The optional pool file contains an array of exact absolute filenames from Resolve. A standalone file check does not test playback.
Use `python -m speech_edit_engine.resolve_otio baseline.json --live reviewed.json` for normal-speed presenter snapshots. Reconcile any nonzero result before adding layers.

Include `kind` (adlib, aside, outro) for protected take decisions and `review_evidence` for protected rejections. A missing reason or unsupported protected removal retains the take for review. Inspect the three reports in `03_Transcripts/QA/<stem>`. Run audit again after trims. A pre-existing cutlist without the original word inventory cannot establish deletion coverage.
