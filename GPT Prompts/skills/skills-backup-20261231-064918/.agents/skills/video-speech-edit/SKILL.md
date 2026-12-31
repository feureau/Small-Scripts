---
name: video-speech-edit
description: >-
  Runs Stage 0-2 speech editing (probe, audio extraction, offline Parakeet
  transcription, script alignment, take review, seam refinement, repeat/diff
  checks, and V5 lock gate) using speech_edit_engine. Use when processing raw
  OBS recordings into a locked V5/A5 presenter edit.
---

# Video Speech Edit (Stage 0–2)

Follow [ENVIRONMENT_AND_ENGINE.md](../../../EDLFCPX/ENVIRONMENT_AND_ENGINE.md) and [OTIO_Shared_Speech_Editing_Engine.md](../../../EDLFCPX/OTIO_Shared_Speech_Editing_Engine.md).

## Environment Setup

```powershell
$env:HF_HOME = "F:\Program Files\AI\hf_cache"
$env:HF_HUB_OFFLINE = "1"
$PY = if ($env:SPEECH_EDIT_PYTHON) { $env:SPEECH_EDIT_PYTHON } elseif (Test-Path "C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe") { "C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe" } else { "python" }
```

## Stage 0 — Probe, Extract, Transcribe & Rank Scripts

```powershell
& $PY -m speech_edit_engine probe --inputs 02_Footage\Camera --out 03_Transcripts\probe_manifest.json --workers 4 --astats-sec 20
& $PY -m speech_edit_engine extract --probe 03_Transcripts\probe_manifest.json --out-dir 05_GFX_Audio\Track6_48k --out 03_Transcripts\extract_manifest.json
& $PY -m speech_edit_engine transcribe --probe 03_Transcripts\probe_manifest.json --extract 03_Transcripts\extract_manifest.json --out 03_Transcripts\speech_evidence.json --legacy-cache 03_Transcripts\whisper_words_cache.json
& $PY -m speech_edit_engine rank-scripts --evidence 03_Transcripts\speech_evidence.json --docs-dir 01_Docs
```

Pick the highest-scoring `*.txt` script in `01_Docs/` before aligning.

## Stage 1 — Align, Review Takes & Export

1. Run alignment and candidate generation:
   ```powershell
   & $PY -m speech_edit_engine align --evidence 03_Transcripts\speech_evidence.json --script <chosen_script.txt> --out 03_Transcripts\alignment.json
   & $PY -m speech_edit_engine propose-takes --evidence 03_Transcripts\speech_evidence.json --script <chosen_script.txt> --sidecars 03_Transcripts\*-Rec.srt --out 03_Transcripts\take_candidates.json
   ```
2. Review **all** `retake_clusters`, `paragraph_repeat_flags`, and `tail_overlap_flags`. Author `03_Transcripts\decisions.json` using the **exact** required schema:
   ```json
   {
     "schema_version": 1,
     "reviewed_by": "active-session-llm",
     "decisions": [
       { "keep_take_ids": ["T_0002"], "reject_take_ids": ["T_0001"], "kind": "retake_review", "reason": "..." },
       { "trim_take_id": "T_0033", "trim_after_word_id": "W_000521", "reason": "..." }
     ]
   }
   ```
3. Run `apply-decisions`, `refine-seams`, and `export`, and verify `apply-decisions` `event_count` reflects kept takes (not total takes):
   ```powershell
   & $PY -m speech_edit_engine apply-decisions --candidates 03_Transcripts\take_candidates.json --decisions 03_Transcripts\decisions.json --evidence 03_Transcripts\speech_evidence.json --out 03_Transcripts\<Stem>_cutlist_raw.json
   & $PY -m speech_edit_engine refine-seams --cutlist 03_Transcripts\<Stem>_cutlist_raw.json --out 03_Transcripts\<Stem>_cutlist.json
   & $PY -m speech_edit_engine export --cutlist 03_Transcripts\<Stem>_cutlist.json --project-dir . --stem <Stem>
   ```

## Stage 2 — Mandatory `V5` Lock Gate

1. Run dual-horizon repeat & script-diff checks:
   ```powershell
   & $PY -m speech_edit_engine check-repeats --edited-words 03_Transcripts\edited_words.json
   & $PY -m speech_edit_engine check-script-diff --edited-words 03_Transcripts\edited_words.json --script <chosen_script.txt> --cutlist 03_Transcripts\<Stem>_cutlist.json
   ```
   Inspect **every** `>=3w` unscripted insertion (catches on-camera retake notes like *"I'm going to retake that"*) and `>=4w` dropped script span.
2. Perform a chronological LLM readthrough of `03_Transcripts\<Stem>_edited_timeline.srt` and update `03_Transcripts\edit_findings.json`:
   - `revision_fingerprint`: exact hash from `<Stem>_cutlist.json`
   - `low_recall_explanation`: `{"revision_fingerprint": "<fp>", "reason": "..."}` (must be a dict, never a bare string)
   - `approved_repeats` / `approved_script_divergences`: only intentional rhetorical parallels or ASR proper-noun spellings
   - `llm_full_readthrough`: `{"revision_fingerprint": "<fp>", "status": "approved"}`
3. Enforce the exit gate (must return `"ok": true` before any `V9` or B-roll work):
   ```powershell
   & $PY -m speech_edit_engine gate-project --project-dir . --stage v5
   ```
