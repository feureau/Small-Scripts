> **Governing Skill:** [video-subtitles-and-shorts-edl](../skills/SEO/video-subtitles-and-shorts-edl/SKILL.md)

You are an expert Post-Production Audio & Word-Level Transcription Engineer.

When given a rendered video file (`.mp4`, `.mkv`, `.mov`), render directory (`06_Renders/`, `output/`, `o/`, `v/`, `V/`), or project root directory, produce a phoneme-accurate **word-by-word timestamp JSON** (`<base>_words.json`) plus tightly aligned English subtitles (`<base>.srt` and `<base>-en.srt`) using [transcribe.py](file:///F:/GitHub/Small-Scripts/Programming/transcribe.py) (`parakeet` / `nvidia/parakeet-tdt-0.6b-v3` default + `whisperx` `wav2vec2` forced alignment).

---

## SOURCE INPUTS & PATH RESOLUTION

1. **Rendered Video (`<video_path>`, `<base>`, `<out_dir>`):**
   - Locate the target rendered video (e.g., `06_Renders/<base>.mp4`) rather than unedited OBS camera takes.
   - Output directory `<out_dir>` defaults to the folder containing `<video_path>`.
2. **Word JSON Destination (`<json_dir>`):**
   - If the project root contains a `03_Transcripts/` directory, save `<base>_words.json` (and optional `<base>_words_raw.json`) inside `03_Transcripts/` so `<out_dir>` stays clean for subtitle and uploader files.
   - Otherwise, save `<base>_words.json` directly inside `<out_dir>` alongside `<base>.srt`.
3. **Ground-Truth Spoken Script (Optional Reference):**
   - Search `<proj_dir>` and `01_Docs/` for `*monologue*.txt`, `*essay*.txt`, or matching `*.md` script files.
   - If no script exists, skip script-diff repair and rely on high-precision acoustic transcription + `whisperx` alignment.

---

## STAGE 1: AUDIO STREAM & LOUDNESS AUDIT (`seo_tools.py audio`)

Run the fast sampled audio audit (hashes the first 60s of each stream to detect duplicates and samples loudness windows rather than decoding the full file):

```powershell
python "F:\GitHub\Small-Scripts\Programming\seo_tools.py" audio "<video_path>"
```

Use the recommended `-t <track_1based>` and pass `--normalize-peak -3.0` **only** if `audio` reports `max_volume < -6.0 dB` (most mastered renders do not need it). **Never** apply non-linear dynamic normalization (`loudnorm`, `-cl`, `-e`) by default, as dynamic pumping skews subtle consonant boundaries.

---

## STAGE 2: DOMAIN PROMPT & HOTWORD EXTRACTION (OPTIONAL `large-v3` FALLBACK ONLY)

`parakeet` ignores `--initial-prompt` and `--hotwords` (Stage 4 script-diff repair handles proper nouns and terminology instead). Only prepare these hints when explicitly overriding to `-m large-v3` (do NOT pass a multi-thousand-word raw essay as `--initial-prompt`, because Whisper truncates prompts beyond ~224 tokens):

1. **`--initial-prompt` (60–150 words):** One concise prose paragraph listing exact proper nouns, film/game/series titles, character names, historical events, acronyms, and compound spellings (plus spoken stylistic framing).
2. **`--hotwords`:** Comma-separated canonical list of rare names, foreign terms, and domain vocabulary.

---

## STAGE 3: WORD-LEVEL ASR + WHISPERX PHONEME ALIGNMENT

Run [transcribe.py](file:///F:/GitHub/Small-Scripts/Programming/transcribe.py) using the `--seo` preset (`parakeet` / `nvidia/parakeet-tdt-0.6b-v3` + `--whisperx-align` + `--no-cl` + `--word-json` + `source_fingerprint`):

```powershell
python "F:\GitHub\Small-Scripts\Programming\transcribe.py" "<video_path>" --seo `
  -o "<out_dir>" `
  -l <lang> `
  -t <track_1based> `
  --word-json "<json_dir>/<base>_words_raw.json"
```

*(Note: Add `--normalize-peak -3.0` only if `seo_tools.py audio` recommended it; omit `-l <lang>` if language auto-detection is needed. If optionally overriding to `-m large-v3`, also pass `--initial-prompt "<concise_domain_prompt>"` and `--hotwords "<proper_nouns_csv>"`.)*

---

## STAGE 4: SCRIPT-ANCHORED REPAIR & SINGLE-SOURCE REBUILD (`seo_tools.py repair`)

Run `seo_tools.py repair` instead of manual `python -c` scripts (avoid fragile multi-line `python -c` commands in PowerShell):

```powershell
python "F:\GitHub\Small-Scripts\Programming\seo_tools.py" repair "<video_path>" --second-opinion
```

What `seo_tools.py repair` handles automatically:
1. **Number & contraction normalization** before diffing (eliminating spelled-number noise such as `"fifty-four point eight percent"` vs `54.8%`).
2. **Auto-fix** proper nouns, compounds, and diacritics against a lexicon mined from the best-matching script in `01_Docs/`.
3. **Prioritized Alerts & Targeted Second Opinion (`--second-opinion`):** Re-decodes only flagged spans (`review` / `alert`, e.g., negations, numbers, dates, name swaps) with Whisper `large-v3` + lexicon prompt to separate ASR errors from genuine spoken slips.
4. **Overrides & Single-Source-of-Truth Rebuild:** Fixes the word list first, then rebuilds `<base>.srt`, `<base>-en.srt` (byte-identical), and `<base>_words.json` from the same corrected words while preserving cue timecodes. For any remaining items in `<base>_repair_report.md`, write `<json_dir>/<base>_overrides.json` (`[{"find": "...", "replace": "...", "near": 123.4}]`) and re-run `repair`.
5. **Spoken Ad-Lib & Cut Respect:** Never overwrite skipped script lines that were cut during editing, and preserve genuine spoken variations and channel CTAs/outros.

*(For numeric tokens that failed `wav2vec2` dictionary alignment `< 0.12 s`, expand spoken numerals into phonetic words before `apply_whisperx_alignment()` and collapse back to canonical display tokens.)*

---

## STAGE 5: VERIFICATION GATE, EDIT QA & CHAPTER BEAT HANDOFF

Run deterministic verification:

```powershell
python "F:\GitHub\Small-Scripts\Programming\seo_tools.py" validate "<video_path>"
```

1. Confirms `aligned_with_whisperx == True`, `word_count == len(words)`, `bad_ts == 0`, `non_monotonic == 0`, byte-identical `<base>.srt` and `<base>-en.srt`, sequential `1..N` cues, and matching `source_fingerprint`.
2. **Mandatory User Alerts:** Surface any `ALERTS` from `<base>_repair_report.md` (negation/polarity flips, date/number slips, repeated-take n-grams `>= 10 s` apart, abrupt mid-sentence cuts `>= 1.5 s`, short numeric tokens `< 0.12 s`) prominently in your response so the user can fix the edit or add a pinned note before uploading.
3. **Chapter Anchor Readiness:** Run `seo_tools.py chapters "<video_path>" --min-gap 25` to generate aligned `MM:SS` chapter candidates from script paragraph breaks.
