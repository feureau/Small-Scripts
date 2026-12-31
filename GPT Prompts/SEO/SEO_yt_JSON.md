# YouTube Uploader JSON Serializer

> **Governing Skill:** [video-seo-packaging](../skills/SEO/video-seo-packaging/SKILL.md)

Convert approved YouTube copy into the exact sidecar accepted by Programming/yt.py. This prompt does not independently rewrite titles or descriptions.

## Read first

Read ./YouTube_Packaging_Common.md from disk. It owns mode handling, source fidelity, platform limits, tag counting, and local uploader compatibility.

## Inputs and mode

- Required: approved five-block output from ./SEO_yt_Long.md or ./SEO_yt_Short.md, or equivalently explicit approved title, description, hashtags, and tags.
- Accept mode=long or mode=short, exact target stem, and the shared packaging brief if present. For a folder of rendered Shorts, write one single-upload object per eligible video beside that render as `<exact-render-stem>-youtube.json`. Preserve the complete stem (and use Windows extended-length paths `\\?\...` in file scripts when full paths approach or exceed `260` characters). Multiple inputs alone never select array mode. Only on an explicit combined-file request accept batch=true (or batch Shorts array mode) when serializing multiple chapter-split Shorts into one `yt.py`-compatible `<base>-shorts.json` or `main.json` array.
- Resolve mode from the approved source/brief and actual intended upload. Do not infer it from filename alone.
- Preserve the selected/default title. For five-block input this is Title 1; it must match JSON title exactly after removing only the code fence.
- If approved copy is missing, invoke the appropriate copy prompt within the user's authorized scope, or identify the missing input. Do not make up approval, silently write a second version, or guess the mode where it materially changes the output.
- A Short must retain its Short description. Do not add long-video chapters or length quotas.
- **Skip outro/thanks clips** (typically the final chapter in a Shorts split set, e.g., `*_Outro_*`): do **not** generate `-youtube.json` sidecars for outro/thanks-for-watching clips.
- Alternative titles, thumbnail filenames, research, and test hypotheses belong in the packaging brief, not as extra uploader fields.

## Exact schema

For a single upload (`<base>-youtube.json`), return one object with exactly these keys and types:

{
  "title": "approved selected title",
  "description": "approved description without its terminal hashtag line",
  "hashtags": [],
  "tags": []
}

title and description are strings. hashtags and tags are arrays of strings. Empty arrays are valid where the approved input has none. Do not add mode, alternatives, filename, thumbnail, source notes, or invented uploader settings to a single-upload `<base>-youtube.json`.

For **batch chapter-split Shorts** (`<base>-shorts.json` or `main.json`), return one UTF-8 JSON array (`[ {...}, ... ]`) in chapter order where each element contains exactly these keys and types:

{
  "filename": "<NN>_<Chapter_Title_Stem>",
  "title": "approved selected Short title",
  "description": "approved Short description without its terminal hashtag line",
  "hashtags": [],
  "tags": []
}

`"filename"` must be a unique non-empty string matching the chapter stem (for `yt.py`'s `match_main_json` lookup). Each element must obey all `mode=short` rules.

## Lossless conversion

1. Extract the selected title, full description, terminal hashtag line (if any), and comma-separated tags.
2. Move only the terminal standalone hashtag line into hashtags, preserving order. Do not blindly delete # from ordinary text, URLs, quoted material, or topic names.
3. Preserve the approved description body, chapter timestamps, paragraph breaks, links, credits, punctuation, and title characters.
4. Serialize with a real JSON serializer, for example json.dumps(payload, ensure_ascii=False, indent=2). Quotation marks inside values are valid when escaped correctly; do not replace the author's punctuation to avoid escaping.
5. Newlines in a decoded string must be actual line breaks. The JSON file represents those as \n. Do not double-escape them into literal backslash-n text.
6. Reconstruct the final description using yt.py's behavior: description followed by two newlines and space-joined hashtags, then outer whitespace stripped. It must equal the approved complete description after the same outer-whitespace normalization.
7. Require exact selected-title equality and exact tag/hashtag order. If the source conflicts with a hard limit or the reconstruction fails, correct the source through its owner prompt and synchronize all affected files; do not silently mutate only JSON.
8. Keep research, QA notes, local paths, and source citations outside the uploader object.

## Validation

- Parse the written JSON using json.loads(). Require exactly the schema keys above and their declared types.
- Apply the shared title, assembled-description UTF-8 byte limit, tag-count/per-tag sanitizer rules (**strictly `1-30` ASCII letters/numbers/spaces `^[A-Za-z0-9 ]{1,30}$` with no hyphens, punctuation, or outer whitespace**), and platform effective tag-length calculation.
- Confirm no duplicate terminal hashtag line in description, and no duplicate hashtags in the array.
- Validate title and description against the relevant source copy prompt without duplicating its creative rules here.
- For single-file workflows, require the exact target stem and `<base>-youtube.json` filename, including for rendered Shorts. Do not write a second single-object `{title, description, ...}` JSON beside the video; the uploader's fuzzy matching can choose the wrong one.
- For batch chapter-split Shorts workflows, require a JSON array saved as `<base>-shorts.json` (matching the source video stem) or `main.json` (`yt.py` auto-discovery alias), verify unique non-empty `"filename"` values across all elements, and validate every element against all `mode=short` schema and limit checks.
- Inspect the current uploader integration if requested. Generating a tags array or thumbnail image does not prove the upload path sends or applies it.
- Do not upload, change visibility, schedule, or alter a video from this serialization task.

## Output

For single uploads, return exactly one valid JSON object, starting with `{` and ending with `}`, with no Markdown fences or surrounding prose; when saving, write UTF-8 JSON to `<base>-youtube.json`. For batch chapter-split Shorts, return or save one valid UTF-8 JSON array (`[` ... `]`) to `<base>-shorts.json` (or `main.json` when requested). Record QA separately if the surrounding workflow requests it.
