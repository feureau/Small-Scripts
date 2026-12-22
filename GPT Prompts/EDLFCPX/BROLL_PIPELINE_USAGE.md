> **Before execution, read the [shared frame-rate contract](OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

Each library item needs native src_fps (e.g. "24000/1001"), decoded total_frames, dur_ms and path. Use the approved edited_words.json and matching cutlist.

# B-roll pipeline usage (speech_edit_engine)

> Canonical copy lives here in `GPT Prompts/EDLFCPX` alongside the pipeline specs. **Read [ENVIRONMENT_AND_ENGINE.md](ENVIRONMENT_AND_ENGINE.md) first** — always invoke `C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe` directly (no bare `python`/`py`, no `.venv`/`uv`/`--target`) with `HF_HOME=F:\Program Files\AI\hf_cache` and `HF_HUB_OFFLINE=1`. The Blitzo project paths below are a worked example; swap in your own project dir, cutlist, library index, and ceilings. Engine implementation: `speech_edit_engine/broll.py` in `F:\GitHub\Small-Scripts\Programming\speech_edit_engine`.

The B-roll intercut workflow is now a first-class engine module (`speech_edit_engine.broll`),
exposed as five CLI subcommands. Run from any shell with the engine on PYTHONPATH.

## One-shot (recommended for a new batch)

```
speech-edit broll-pipeline   --batch 03_Transcripts/scratch/broll_batch_template.json   --edited-words 03_Transcripts/edited_words.json   --library-index "E:/Movies/Hellaverse/Helluva Boss/broll_transcript_index.json"   --cutlist 03_Transcripts/scratch/cutlist_repaired_v2.json   --project-dir . --stem Blitzo_Past_Could_Destroy_His_Future   --plan 03_Transcripts/Blitzo_Past_Could_Destroy_His_Future_broll_plan.json   --ceilings "E:/Movies/Hellaverse/Helluva Boss/episode_ceilings.json"   --ffmpeg "C:/Users/Feureau/AppData/Roaming/Tools/ffmpeg.exe"
```

This mines the batch against the record clock, validates bounds + end-card ceilings, dedupes
against existing cues, extracts 4-frame QA strips, reports/repairs dark frames, exports the
OTIO+XML, runs the frame-exact read-back gate, and renders the spotting sheet.

## Stepwise

- `broll-mine`   -> validated new-cues JSON (+ merged cue list)
- `broll-qa`     -> strip JPEGs + dark-cue report
- `broll-fix`    -> brightest-window repair for dark cues (record span unchanged)
- `broll-export` -> OTIO + XML + gate + spotting sheet (+ optional contact sheets)

## Batch item format (see broll_batch_template.json)

`anchor` must be a phrase that appears verbatim (ASR-tolerant) in edited_words.json.
`src_in_sec` is the source clip start in the episode. `protected_regions` (pipeline option)
are record-frame spans that must stay on camera (e.g. a CTA); overlapping candidates are dropped.

## Scene Registry & Copyright-Safe Helpers (`speech_edit_engine.broll`)

For feature films / copyrighted TV (where blind timestamp sweeps cause wrong-character clips and `> 3.5s` holds trigger Content ID):
- Maintain `<broll_dir>/scene_registry.json` (`scene_id`, `episode_code`, `src_start_s`, `src_end_s`, `characters_visible[]`, `tags[]`, `visually_verified: true`) alongside `broll_transcript_index.json`. For official trailers, extract 4s-interval contact sheets and set exact **pre-title-card ceilings** in `episode_ceilings.json` before logos/slates/countdowns.
- Use `propagate_atom_context(...)` (`~45s` horizon) for pronoun continuations and `split_long_gaps_contextual(...)` (`max_gap_s=20.0`) instead of left-to-right bucket cutoffs.
- Use `chain_beat_to_micro_clips(...)` to split clause-safe beats into varied `1.70s–3.40s` (`<= 3.50s`) word-snapped clips.
- Use `allocate_non_overlapping_slot(...)` to rotate across verified scene pools with `>= 2.2s` true interval separation (`interval_gap_sec`), avoiding modulo wraparound collisions.
- Validate via `check_broll_repetitions(...)` and `gate_broll_export(..., check_overlaps=True, window_clips=5, copyright_safe=True, excluded_patterns=("do not use",), check_media_exists=True)`.

## Relocation

`broll-export` resolves media by basename under the project dir, so moving the project root
(e.g. D:\Filmmaking -> E:\toupload) no longer breaks export. B-roll library paths
(E:\Movies\...) are used as-is.
