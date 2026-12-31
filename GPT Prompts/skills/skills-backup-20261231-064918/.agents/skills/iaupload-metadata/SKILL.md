---
name: iaupload-metadata
description: >-
  Generate and validate metadata.json files for folders in e:\toupload (or another
  specified upload directory) to be consumed by iaupload.py for Internet Archive
  uploads. Use when the user asks to create, generate, update, or verify
  metadata.json / JSON metadata for new upload folders.
---

# iaupload.py Metadata Generator

Creates rich, schema-compliant `metadata.json` files at the root of upload folders (default: `e:\toupload`) for `iaupload.py`.

## Required Schema & Defaults

Every `metadata.json` must use UTF-8 encoding and include:

| Field | Value / Rule |
| :--- | :--- |
| `title` | **Must start with the date/range prefix** from the folder name (e.g., `2026-12-26 - Stolitz’s Biggest Problem Was Never Just Communication`, `1792-1809 - Yogya Residency Letters`). Convert underscores to spaces when cleaning folder names (`2026-12-13 - Vassago_The_Road_to_Hell_` → `2026-12-13 - Vassago The Road to Hell`). |
| `date` | `YYYY-MM-DD`, `YYYY-MM-DD`-style range (`1792-1809`, `1810-1811`), or `YYYY`. |
| `creator` | Always `"Feureau"` unless the user explicitly asks to override it. |
| `license` | Always `"GPLv3"`. |
| `licenseurl` | Always `"https://www.gnu.org/licenses/gpl-3.0.html"` (**must be `https://`**; `http://` causes `iaupload.py` to fall back to `[0] Custom` instead of `[1] GPLv3`). |
| `mediatype` | `"movies"` for video projects, recordings, gameplay, or ASMR; `"texts"` for scanned books, PDFs, or historical archival collections. |
| `description` | Substantive, accurate summary grounded in the folder's actual content. For video essays with chapter lists, include the YouTube title line, summary paragraphs, and `Chapters:` block (omit engagement/CTA questions). Match the language of the video when spoken in Indonesian/etc. |
| `subject` | Array of specific, relevant keyword strings (avoid empty or generic 1–2 tag lists). |
| `language` | Optional (e.g., `"en"` for English historical archives). |

## Workflow

### 1. Scan for Missing Folders
Scan the target directory (default `e:\toupload`) and identify folders missing `metadata.json`. Leave existing valid `metadata.json` files untouched unless the user asks to revise them.

### 2. Inspect Folder Contents (Priority Order)
Check sources inside each missing folder in this order:
1. **YouTube SEO JSON sidecars (`*-youtube.json`):** Look in `06_Renders\`, `06_Renders-v2\`, `06_Renders_v2\`, `07_SEO\`, `08_SEO\`, and `Ready to Upload\`. If both v1 and v2 render folders exist, compare timestamps and prefer the newest/v2 cut.
2. **Gameplay / Replay batches (`Ready to Upload\*-youtube.json`):** Separate full-match JSONs from `_Replay_` short JSONs. Summarize the whole batch (match count, replay count, maps, heroes, key moments) into one cohesive `description` and merge the key characters, maps, modes, and game names into `subject`.
3. **Draft YouTube text (`*yt*.txt`), monologues, or essays (`01_Docs\*.txt`, `01_Docs\*.md`, root `*.txt`):** For `*yt*.txt`, parse the `=== OPTION 1 ===` block and trailing comma-separated tag line. Otherwise read the essay/monologue opener to summarize accurately.
4. **Subtitles (`*.srt`):** Inspect `.srt` files (in `o\`, `03_Transcripts\`, `06_Renders\`, or root) to determine the exact topic and spoken language.
5. **Archival / Book collections (`*_meta.xml`, `index.html`, `manifest.json`, `data.json`, `*.md`):** Set `mediatype` to `"texts"`. Extract date range, archival repositories, historical scope, and scan counts; credit source historians (e.g., Prof. Peter Carey) in `description` and `subject`. Omit `identifier` unless the user asks to target an existing Internet Archive item.
6. **No text/transcript present:**
   - For ASMR folders (or when the user identifies them as ASMR), frame descriptions around the sounds/actions and include tags like `"ASMR"`, `"no talking"`, `"satisfying sounds"`.
   - For raw gameplay captures (e.g., standalone `.mp4` files), write a concise, honest summary noting the file count and date.

### 3. Write `metadata.json` Safely
- Write `metadata.json` directly into each folder root as UTF-8 (`indent=4`, `ensure_ascii=False`).
- **Preserve exact Unicode characters** in folder paths (such as curly apostrophe `’` U+2019 or `ø` U+00F8) so no duplicate directories are created on Windows.
- Do not leave throwaway `.py` scripts inside `e:\toupload`.

### 4. Validate
Run the bundled validation script:

```pwsh
python "C:\Users\Feureau\.agents\skills\iaupload-metadata\scripts\validate_metadata.py" "e:\toupload"
```

Confirm:
- `Total errors: 0`
- Every folder has the expected `mediatype` (`movies` vs. `texts`)
- Titles start with the folder's `date`
- `creator` is `"Feureau"`, `license` is `"GPLv3"`, and `licenseurl` is `"https://www.gnu.org/licenses/gpl-3.0.html"`

Report the created files (with clickable `file:///` links, URL-encoding spaces and non-ASCII characters) and validation output to the user.
