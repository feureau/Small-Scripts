# speech_edit_engine

Persistent local speech editing, mixed-rate timing, verification, and `Resolve_OTIO v1.0` / CMX 3600 `.edl` / FCP7 `xmeml v5` `.xml` export engine implementing [OTIO_Shared_Speech_Editing_Engine.md](../../GPT%20Prompts/EDLFCPX/OTIO_Shared_Speech_Editing_Engine.md) and [OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md](../../GPT%20Prompts/EDLFCPX/OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md).

## Installation

```powershell
pip install --no-build-isolation --no-deps -e F:\GitHub\Small-Scripts\Programming\speech_edit_engine
```

## CLI Subcommands (`speech-edit` / `python -m speech_edit_engine`)

- `smoke-test`: Run CUDA smoke tests on `deepdml/faster-whisper-large-v3-turbo-ct2` (`float16`) and `nvidia/parakeet-tdt-0.6b-v3` (`float32`), plus CrisperWhisper/Nyra local cache & license status check.
- `probe`: Probe media files (`ffprobe` + `ffmpeg astats`), PTS offsets, content fingerprint, and 1-based embedded Resolve audio channel indices (`select_recommended_vocal_input` prefers 6-track OBS Track 6 raw / ch 11 -> Track 5 fallback -> 1-track Track 1).
- `extract`: Constant-gain 16 kHz mono WAV extraction (`pan=mono|c0=c<ch>,volume=<gain>dB`) + native-rate high-passed full-band WAV (no `lowpass=f=3500`, no `loudnorm`/`dynaudnorm`).
- `transcribe`: RMS-chunked (`<= 10.0s`) CUDA Faster Whisper transcription emitting `speech_evidence.json` and backwards-compatible `whisper_words_cache.json`.
- `align`: Monotonic ordered sequence alignment (`_ordered_token_similarity`, immune to `token_set_ratio` subset inflation) against `*monologue*.txt`.
- `propose-takes`: Chronological retake clustering, `*-Rec.srt` 15s-window cross-diff, stretched-word guard, ghost-speech island scan, empty-SRT/outro/stacked-word hallucination detection, `100`-word tail-vs-head overlap & `k=1` stutter detection, and monotonic `source_id` order validation.
- `apply-decisions`: Apply explicit take keep/reject decisions into a canonical mixed-rate cutlist (`<stem>_cutlist.json`) without silently deleting unexplained speech.
- `refine-seams`: 5 ms full-band RMS waveform-anchored seam refinement (`4f` pre-roll, `4f` mid-sentence / `6f` sentence-end post-roll), `<= 29f` (`1.20s`) mid-take coalescing (including negative-gap handle overlaps), valley-seeking drop bounds, and 3-frame outside-boundary energy guard.
- `reconstruct-dialogue`: Continuous edited dialogue WAV, `seam_audit.mp3` (2.5s pre/post with tone marker), and `~90s` review chunks.
- `audit`: Structural invariant checks, independent Parakeet TDT v3 CUDA verification (ordered `fuzz.ratio`), and `audit_timeline_items()` live-timeline verification (`0` gaps, `0` hallucinations, `0` cross-clip repeats, `0` boundary stutters).
- `export`: Regenerates `Resolve_OTIO v1.0` `.otio`, CMX 3600 `.edl`, FCP7 `xmeml v5` `.xml` (with `<enabled>`/`<locked>` at track bottom), `edited_words.json`, `*_edited_timeline.srt`, and `edit_report.md` from one revision fingerprint.
- `scenes`: Reusable PySceneDetect shot-boundary extractor.

## Backend Activation Status

- **Faster Whisper (`deepdml/faster-whisper-large-v3-turbo-ct2`, CUDA `float16`)**: Active production baseline (verified on RTX 4070 SUPER).
- **Parakeet TDT v3 (`nvidia/parakeet-tdt-0.6b-v3`, CUDA `float32`, Transformers 5.22.2)**: Active independent verification ASR (verified on RTX 4070 SUPER, `local_files_only=True`).
- **CrisperWhisper (`nyralabs/CrisperWhisper2.0_large` + `nyralabs/nyra_forced_aligner_en`)**: Pending — Python packages (`crisperwhisper 2.1.0`, `nyra-forced-aligner 0.3.2`) are installed, but HF model weights are not cached locally and `CrisperWhisper2.0_large` carries a non-commercial research license.
