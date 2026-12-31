# Environment & Canonical Engine Reference

> **Governing Skills:** [video-essay-pipeline](../skills/EDLFCPX/video-essay-pipeline/SKILL.md) and [video-speech-edit](../skills/EDLFCPX/video-speech-edit/SKILL.md)
>
> **Master Pipeline Router:** Read [PIPELINE.md](PIPELINE.md) first for the skill-first workflow (`rank-scripts` → `V5` lock `gate-project --stage v5` → `V9` + B-roll → `assemble-resolve` / `audit-resolve` → `gate-project --stage full`).

**Last Updated:** 2026-12-26

## Universal 5-Line Preflight (Run First on Any LLM / Harness)

Before writing a single pipeline script or running ASR/FFmpeg/B-roll commands, verify the host environment using system Python 3.13:

```powershell
$env:HF_HOME = "F:\Program Files\AI\hf_cache"
$env:HF_HUB_OFFLINE = "1"
& "C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe" -c "import speech_edit_engine, opentimelineio, torch; print(speech_edit_engine.__file__, opentimelineio.__version__, torch.cuda.is_available())"
& "C:\Users\Feureau\AppData\Roaming\Tools\ffmpeg.exe" -version | Select-Object -First 1
```

If `speech_edit_engine.__file__` does **not** resolve inside `F:\GitHub\Small-Scripts\GPT Prompts\EDLFCPX\speech_edit_engine`, stop and fix `PYTHONPATH` — **never** re-implement the engine under `D:\Programming\` or `<proj_dir>`.

## Canonical Paths

| Component | Path | Notes |
|---|---|---|
| **Canonical Speech Engine** | `F:\GitHub\Small-Scripts\GPT Prompts\EDLFCPX\speech_edit_engine` | 26-module package, 51+ unit tests. Already editable-installed in Python 3.13 (`python -m speech_edit_engine`). **NEVER** create a duplicate under `D:\Programming\`. |
| **Python 3.13 Interpreter** | `C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe` | System Python — already has `opentimelineio 0.18.1`, `torch 2.13.0+cu130`, `faster-whisper 1.2.1`, `ctranslate2`, `transformers`, and `speech_edit_engine` installed. |
| **HuggingFace Model Cache** | `F:\Program Files\AI\hf_cache` (`HF_HOME`) | Already caches `deepdml/faster-whisper-large-v3-turbo-ct2`, `Systran/faster-whisper-large-v3`, `medium.en`, `base.en`, `tiny.en`, and `nvidia/parakeet-tdt-0.6b-v3`. Always set `HF_HUB_OFFLINE=1` and `local_files_only=True`. |
| **FFmpeg** | `C:\Users\Feureau\AppData\Roaming\Tools\ffmpeg.exe` | Not on PATH; pass explicitly or via `env.tool("ffmpeg")`. |
| **Prompt Library Symlink** | `D:\Filmmaking\EDLFCPX` → `F:\GitHub\Small-Scripts\GPT Prompts\EDLFCPX` | All `OTIO_*.md` specs live here. |

## System Python & Offline Model Cache Rule

- **ALWAYS invoke system Python directly:** `C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe` (never bare `python`, `python3`, `py`, `conda`, or `uv run` without verifying `sys.executable`), where `torch`, `faster_whisper`, `ctranslate2`, `transformers`, `opentimelineio`, and `speech_edit_engine` are already installed.
- **NEVER** create local virtual environments or run `pip install --target` into `D:\Filmmaking\.unsloth-packages` (or any project folder).
- **ALWAYS** keep `HF_HOME=F:\Program Files\AI\hf_cache` and `HF_HUB_OFFLINE=1` (`local_files_only=True`). **NEVER** let an agent harness redirect `HF_HOME`, `HF_HUB_CACHE`, or `XDG_CACHE_HOME` into `D:\Filmmaking\.cache` or re-download models that already exist in `F:\Program Files\AI\hf_cache\hub`.

## Project Self-Containment Rule

Every project run **MUST** keep all temporary/scratch files, plus copies of the prompts and scripts used to execute it, **inside that project's own subfolders**:
- `<proj_dir>/scratch/` — seam audit reels, probes, intermediate WAVs/JSONs
- `<proj_dir>/01_Docs/prompts_used/` — copies of the exact `EDLFCPX/*.md` prompts used
- `<proj_dir>/01_Docs/scripts_used/` — copies of any project-specific driver or recovery scripts used

**NEVER** write loose scripts, contact sheets, frames, or shared `_pipeline_work/` folders into `D:\Filmmaking\` root.

## Guardrails Learned from Production Runs (Doomsday)

1. **Always check `import speech_edit_engine` first** — verify it resolves to `F:\GitHub\Small-Scripts\GPT Prompts\EDLFCPX\speech_edit_engine` before writing any custom pipeline code.
2. **OBS Multi-Track Mapping:** `OBS Track N == ffmpeg stream index N` (no off-by-one). For 6-track OBS MKVs, Track 6 is stream 6 (quiet raw mic, `-36..-42 dB` RMS, time-aligned at 0 ms); always peak-normalise in memory before ASR.
3. **Parakeet TDT v3 Default & Repeat Gate:** `speech-edit transcribe` defaults to **Parakeet TDT v3 (`nvidia/parakeet-tdt-0.6b-v3`, FP32, RMS-isolated `<= 10.0s` chunks)**; Faster-Whisper (`deepdml/faster-whisper-large-v3-turbo-ct2`) remains available via `--model` for cross-checks/overrides. Trim mixed takes via `trim_take_id` + `trim_after_word_id`/`trim_before_word_id` in `decisions.json`, and run `speech-edit check-repeats --edited-words 03_Transcripts/edited_words.json` before Resolve assembly so zero unaddressed tail overlaps or stumbles ship.
4. **Pause Trimming:** Never rely solely on unbroken 5 ms RMS valleys to detect dead air — breaths and mic clicks break long pauses into sub-threshold fragments. Cross-check ASR word gaps against RMS energy.
5. **Direct HDR Resolve Assembly (`assemble-resolve` / `assemble-from-otio`):** Always import **`1. Assembly <rate> HDR.drt`** (never `CreateEmptyTimeline()`), rename `"Assembly"` → `<Project Folder Name>` (auto-suffixing collisions with `(prev)`), use hyphenated **`-top.mkv`** / **`-vertbot.mkv`** / **`-top-en.srt`** / **`-top-zh.srt`** / **`-top-shorts-3min.edl`** suffixes on dual horizontal/vertical renders and companion files (matches `Vertical Hybrid Duo Seam Hardsub HD - Chapter Split - {HDR|SDR}` in `vid.py.preset.json`: `duo_top_suffix: "-top"`, `duo_bot_suffix: "-vertbot"`, `suffix_filter: "-en"`, `edl_suffix_filter: "-shorts,-shorts-3min"`), preserve `V7`/`V8` HDR adjustment clips and Fairlight routing, map presenter camera audio to **Mono Track 6 ch 11 on `A5` only** (`SetAudioMapping` so `A6`–`A10` stay clean), keep linked B-roll audio at **`0.0 dB`** with native channels (**`V1/A1` & `V2/A2` checkerboard** for 100% full coverage, auto-detected by `assemble-from-otio`; **`V6/A3`** for partial inserts), pass **exclusive `endFrame = int(src_out)`**, and verify `0` gaps.
6. **Parallel Stage 0 Probe (`--workers 4 --astats-sec 20`):** `speech-edit probe` probes audio streams concurrently with per-file progress logging to avoid multi-minute silent hangs on multi-track OBS recordings.
7. **LLM-Curated, Chronological B-Roll (NO Auto-Fill / NO Round-Robin):** Break narration into spoken beats, inspect dense scene contact sheets (`2.0s–3.5s` step), hand-pick exact chronological shots with a 1-line `reason` per clip, pin each narrative section to its exact spoken boundary (`0.25s` = `6f @ 24p = 15f @ 60p` exact multiples), and visually inspect a sequential QA sheet of the placed clips before assembling in Resolve. Never cycle round-robin across episodes mid-thought or step timestamps mathematically.
8. **Dual Graphics Paths & Vector Icons:** Use Remotion/Remocn (`remocn-studio-template`) for stat/portrait overlays, or fast Python/PIL/FFmpeg 60 fps ProRes (`ProRes 422 HQ` FULL / `ProRes 4444` OVL) for editorial typography cards. Always draw checkmarks/icons as vector shapes (never rely on Segoe UI glyph coverage for symbols like `✓`), and inspect a rendered contact sheet before assembling in Resolve.
9. **Resolve Marker EDL Format (`-shorts-3min.edl`):** `vid.py` parses chapter markers with `markerinjector.parse_edl()`. Always emit `00:00:00:00`-based 1-frame CMX 3600 events followed by ` |C:ResolveColorBlue |M:<Name> |D:1` marker lines, with every consecutive segment `< 3:00` (`180s`). Verify with `markerinjector.parse_edl()` before handoff.

## Windows / PowerShell & Cross-Harness Gotchas

- **PowerShell `-c` quoting:** Never use backslash-escaped quotes (`\"`) inside Python `-c '...'` f-strings on PowerShell (`SyntaxError`). Use single quotes, `%` formatting, or a `.py` file inside `<proj_dir>/01_Docs/scripts_used/`.
- **CUDA DLLs on Windows (`faster-whisper`):** Always call `speech_edit_engine.cuda_utils.ensure_cuda_dlls()` before importing `faster_whisper` / `ctranslate2` so `cublas64_12.dll` resolves cleanly.
- **Pillow Windows file lock (`WinError 32`):** When building contact sheets from temp JPEGs, always copy out of the context manager before deleting: `with Image.open(tmp) as im: imgs.append(im.copy())` before `tmp.unlink()`.
- **Harness-agnostic visual QA:** Inspect contact-sheet JPEGs using your harness's native image/file inspection tool (e.g., `read_file` in Antigravity, image input in Claude/Codex/Cursor) rather than assuming a specific tool name.
- **OBS Track 6 Resolve `.otio` Workaround:** DaVinci Resolve's `.otio` importer can ignore `Source Track ID: 6` on multi-track OBS MKVs and fall back to Track 1. Pre-extract Track 6 to `<proj_dir>/05_GFX_Audio/Track6_48k/<stem>.wav` and point `Audio 5` clips to those mono WAVs (`Source Track ID: 0`, `OBS_Source_Track: 6`).
