> **Before execution, read the [shared frame-rate contract](../EDLFCPX/OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

> **Governing Skill:** [video-motion-graphics](../skills/EDLFCPX/video-motion-graphics/SKILL.md) (alongside `remotion-best-practices` and `remocn`).
>
> You are acting as a Documentary Researcher, Senior Remotion Motion Graphics Engineer, Financial Data Visualizer, and DaVinci Resolve Automation Engineer.

Your mission is to perform a **unified visual spotting pass** across the assembled talking-head / monologue A-roll track (`V5` with `A5` in standard `1. Assembly <rate> <HDR-or-SDR>` templates, or `V1` with `A5`/`A6` in simple timelines) and the reference script in `<proj_dir>`, and populate:
- **Video Track 7 (`V7`)** with **100% authentic archival/editorial photographs** (staged in `<proj_dir>/02_Footage/Images/` with untouched originals in `raw/` — or `<proj_dir>/img/` in legacy layouts — and imported into the Media Pool bin **`02_Footage/Images`** or its established legacy equivalent), and
- **Video Track 9 (`V9`)** with **3-Tier Remotion Motion Graphics, Kinetic Typography & Animated Data Scenes** (built with **both** the **`remotion-best-practices`** and **`remocn`** skills, rendered as video-only **ProRes 4444 for alpha overlays** or **ProRes 422 for opaque full-frame cues** into `<proj_dir>/05_GFX_Audio/motion_graphics/renders/` — or `<proj_dir>/motion_graphics/renders/` — and imported into the Media Pool bin **`"Motion Graphics"`**),
while keeping the grading track (**`V8`** `Film Look Creator`, or **`V6`** in legacy timelines) strictly untouched, so `V7` stills sit **underneath** grading and `V9` UI overlays sit **above** grading, plus exporting YouTube chapters while preserving existing `Blue` Shorts markers.

---

For graphics on an edited timeline, use the [Remotion motion graphics workflow](../EDLFCPX/OTIO_Remotion_Motion_Graphics_Pipeline.md) for compositing, animation selection, cue timing, output codecs, and Resolve placement. Follow its [component and design guidance](../EDLFCPX/OTIO_Remotion_Motion_Graphics_Pipeline.md#select-and-adapt-components) and [graded-picture pilot check](../EDLFCPX/OTIO_Remotion_Motion_Graphics_Pipeline.md#pilot-the-hardest-representative-cue) before rendering the full cue set. Use one 1920 × 1080 assembly for partial B-roll and motion graphics unless 100% checkerboard was also approved. Export a project-local .drt backup and keep one delivered working timeline for single-timeline jobs. For archival images, use full-frame compositions by default. Small PiP image boxes require an explicit request. Follow the [shared Media Pool bins](DVR_Timeline_Assembly_From_Plan.md#shared-media-pool-organization).

### PHASE 0: DUAL-SKILL ACTIVATION (`remotion-best-practices` + `remocn`), DISCOVERY & TIMESTAMP RESOLUTION

1. **Activate Both `remotion-best-practices` AND `remocn` (`Remocn/remocn`)**:
   - Before authoring any Remotion compositions, load and follow **both** installed skills:
     - **`remotion-best-practices`** (`SKILL.md`, `remotion-create/REFERENCE.md`, `remotion-markup/REFERENCE.md`, `remotion-markup/transitions.md`, `remotion-markup/motion-blur.md`, `remotion-markup/effects.md`, and `remotion-render/transparent-videos.md`).
     - **`remocn`** (`SKILL.md` and `references/anatomy.md` in `C:\Users\Feureau\.gemini\config\skills\remocn\` / `C:\Users\Feureau\.agents\skills\remocn\`).
   - Fetch **`https://remocn.dev/llms-components.txt`** to shortlist components across *Typography*, *Numbers & Stats*, *Transitions*, *Motion Graphics*, and *Shaders*, fetch **`https://remocn.dev/docs/<section>/<name>.md`** (never guessing prop names or motion lengths), configure `"@remocn": "https://remocn.dev/r/{name}.json"` in `<mg_dir>/studio/components.json`, and install components via **`npx shadcn@latest add @remocn/<name> --yes`** into `src/components/remocn/`.

2. **Connect, Auto-Detect Tracks & Backup Active Timeline**:
   - Connect to DaVinci Resolve via Python (`sys.stdout.reconfigure(encoding='utf-8')`).
   - Query the active timeline (`tl = proj.GetCurrentTimeline()`) for `FPS` (normalize to R), resolution (`tl_w x tl_h`, e.g., `1440x1080` 4:3 or `1920x1080` 16:9), `tl.GetStartFrame()`, and track contents:
     - **Dynamic Track Detection**: Check track `5` (`V5`) vs track `1` (`V1`) to locate the populated A-roll track (`aroll_track`), and detect the effects/grading track (`grade_track = 8` if `tl.GetItemListInTrack("video", 8)` or `aroll_track == 5`, else `6`). Never modify, unlock, or place clips on `grade_track` or empty reserved tracks (`V1`/`V2` in `1. Assembly <rate> <HDR-or-SDR>` templates).
     - **Timeline Backup**: Export a .drt recovery copy into the project before adding visuals. Keep the approved timeline active.

3. **Resolve Project Root (`proj_dir`) & Standard Numbered Folders — NEVER Create an `o/` Folder**:
   - Inspect the first clip on `aroll_track` (`tl.GetItemListInTrack("video", aroll_track)`) and step out of source subfolders (`02_Footage/Audio`, `02_Footage/Video`, `v/`) to locate `proj_dir`. Support numbered workspaces (`01_Docs/`, `02_Footage/Images/{raw,qa}/`, `03_Transcripts/`, `04_Timelines/Images/`, `05_GFX_Audio/motion_graphics/{studio,renders,qa}/`) first, or legacy `img/` + `motion_graphics/` if numbered folders do not exist. **Strictly NEVER create or write files into an `o/` subfolder**:
     ```python
     aroll_track = 5 if (tl.GetItemListInTrack("video", 5) or []) else 1
     grade_track = 8 if ((tl.GetItemListInTrack("video", 8) or []) or aroll_track == 5) else 6
     first_path = (tl.GetItemListInTrack("video", aroll_track) or [])[0].GetMediaPoolItem().GetClipProperty("File Path")
     # Step up from 02_Footage/... or v/ to proj_dir
     cur = os.path.dirname(first_path)
     while os.path.basename(cur).lower() in ("v", "video", "audio", "02_footage", "footage"):
         cur = os.path.dirname(cur)
     proj_dir = cur
     use_numbered = os.path.isdir(os.path.join(proj_dir, "03_Transcripts")) or os.path.isdir(os.path.join(proj_dir, "02_Footage"))
     img_dir = os.path.join(proj_dir, "02_Footage", "Images") if use_numbered else os.path.join(proj_dir, "img")
     img_raw_dir, img_qa_dir = os.path.join(img_dir, "raw"), os.path.join(img_dir, "qa")
     mg_dir = os.path.join(proj_dir, "05_GFX_Audio", "motion_graphics") if use_numbered else os.path.join(proj_dir, "motion_graphics")
     mg_renders_dir, qa_dir = os.path.join(mg_dir, "renders"), os.path.join(mg_dir, "qa")
     for d in (img_dir, img_raw_dir, img_qa_dir, mg_renders_dir, qa_dir):
         os.makedirs(d, exist_ok=True)
     ```

4. **3-Tier Word-Level Timestamp Resolution (`word@rec_f..rec_end_f`)**:
   - Do NOT rely solely on `MediaPoolItem.GetTranscription()`. Resolve both **`rec_f`** (word start) and **`rec_end_f`** (word end) using the first available source:
     - **Tier 1 (Preferred — Cutlist + Whisper Word Cache)**: Load `<proj_dir>/03_Transcripts/*cutlist*.json` + `<proj_dir>/03_Transcripts/whisper_words_cache.json` (or legacy `v/whisper_words_cache.json`) and map each word's source frame inside its kept A-roll item `[GetLeftOffset(), GetLeftOffset() + GetDuration()]` to timeline frames `tl_start + (word_src_f - left_offset)`.
     - **Tier 2 (Timeline `.srt`)**: Parse `<proj_dir>/03_Transcripts/*edited_timeline*.srt` (or `v/` / `output/`).
     - **Tier 3 (Fallback Transcription)**: Run `faster-whisper` (`word_timestamps=True`) on stream `0:a:0` of the kept audio and cache to `03_Transcripts/whisper_words_cache.json`.

---

### PHASE 1: UNIFIED MASTER VISUAL SPOTTING, SPOKEN-SPAN BINDING & COLLISION MATRIX (`V7` + `V9`)

1. **Modality Assignment (Right Visual for Every Beat)**:
   - Analyze the spoken dialogue on `aroll_track` alongside `01_Docs/*monologue*.txt` / `*essay*.txt` in `proj_dir` to build a single **Unified Master Visual Spotting Sheet** before downloading or rendering anything:
     - **Track `V7` — Archival / Editorial Photographs**: Assign whenever specific real-world people (politicians, executives, historical figures), companies, buildings, games/software, hardware/products, institutions, or geographic locations are discussed.
     - **Track `V9` (Tier A) — Kinetic Top Chapter Banners (Remotion Transparent Overlay)**: Assign at major Act breaks and topic transitions (top ~14% of the canvas, lower 85% transparent over speaker) using masked/optical kinetic type reveals (`@remocn/soft-blur-in`, `@remocn/scan-reveal`, `@remocn/unmask-line`, `@remocn/stripe-mask`, `@remocn/focus-blur-resolve`) and `@remocn/blur-out-up` exits.
     - **Track `V9` (Tier B) — Left-Third Kinetic Data, Quote & Word-Swap Callouts (Remotion Transparent Overlay)**: Assign when key statistics, percentages, dollar figures, dates, quotes, or punchy verbal rewrites are spoken (left ~35% of canvas), combining `@remocn` stat/text primitives (`@remocn/slot-machine-roll`, `@remocn/compact-stat`, `@remocn/churn-count`, `@remocn/cut-stat`, `@remocn/strikethrough-replace`, `@remocn/caret-swap`, `@remocn/value-swap`, `@remocn/fade-through`) with live callout accents (`@remocn/squiggle`, `@remocn/trim-burst`, `@remocn/speed-lines`).
     - **Track `V9` (Tier C) — Full-Screen Kinetic Typography Posters, `<TransitionSeries>` Sequences & Data Diagrams (Remotion Full Canvas)**: Assign to rhetorical hooks, myth-vs-reality flips, thesis verdicts (`@remocn/word-pullback`, `@remocn/word-stream`, `@remocn/speed-ramp-word`, `@remocn/block-swap`, `@remocn/chunk-stack`, `@remocn/embargo-lift`), and multi-point analytical charts, hierarchies, or `@remocn` Numbers/Motion-Graphics scenes (`area-compare`, `concentric-scale`, `dumbbell-shift`, `chart-morph`, `venn-merge`) requiring the full `tl_w x tl_h` canvas.

2. **Spoken-Span Boundary Binding (Zero Fixed-Length Cookie-Cutter Durations)**:
   - Never assign a fixed duration constant per tier (e.g., `108f`, `120f`, `144f`, `192f`, `360f`). Every `V7` and `V9` spot MUST declare **dual word anchors** plus its exact spoken text:
     - `start_word`: `"<word>@<rec_f>"` — exact word where the subject, list item, stat, or claim begins.
     - `end_word`: `"<word>@<rec_end_f>"` — final word of that relevant clause/sentence before the speaker pivots.
     - `spoken_span_text`: exact transcript substring from `start_word` through `end_word`.
   - **Deterministic `[rec_in, rec_out]` Math**:
     - **`rec_in`**: For `V7`, set `start_word.rec_f - 0..4f` (snap to an adjacent A-roll cut seam **only** if that cut seam sits within `<= 10f` of `start_word.rec_f` — never back up into an earlier unrelated clause). For `V9`, set `start_word.rec_f - 6f` (`0.25s` lead-in so the 14-frame spring arrival lands cleanly on the spoken keyword/number).
     - **`rec_out`**: Set `end_word.rec_end_f + 6..10f` (brief settle in the natural breath at clause end), strictly clamped to **`<= next_clause_first_word.rec_f - 2f`** so the graphic never bleeds into the next sentence.
   - **Context-Adaptive Duration Expectations (Not Rigid Floors)**:
     - **Rapid-Fire Spoken Lists (`1.0–2.8s` per item)**: When naming sequential games, companies, or entities in one breath, cut `V7` stills strictly from `item[i].start_word.rec_f` to `item[i+1].start_word.rec_f` using hard cuts or `4f` micro-dissolves + post-append `SetRightOffset` trimming in Resolve.
     - **Standard Spoken Clauses & Tier B Cards (`60–216f` / `2.5–9.0s`)**: Let actual spoken clause length dictate the exact frame count (`end_word.rec_end_f - start_word.rec_f`).
     - **Sustained Single-Subject Discussions (`168–260f` / `7.0–10.8s`)**: Hold across a multi-clause explanation of the same subject (or step cleanly between two distinct stills at the sentence break) rather than cutting mid-thought at a `144f` ceiling.
     - **Tier C Analytical Scenes (`180–432f` / `7.5–18.0s`)**: Span strictly from the setup word of the analysis to the final word of its takeaway sentence.
   - **Automated 4-Rule Boundary & Anti-Cookie-Cutter Validator** (run before any render or timeline edit):
     1. *No Early Entry Padding*: Error/flag if `start_word.rec_f - rec_in > 16f` (`0.67s`).
     2. *No Mid-Clause Cutoffs*: Error if `rec_out` ends between two words in the same clause (`gap < 8f` with no trailing `, . ? ! ; —`).
     3. *No Next-Sentence Bleed*: Error if `rec_out` extends `> 10f` past sentence-ending punctuation into the start of the next sentence.
     4. *Anti-Cookie-Cutter Check*: Warn/fail if **`> 20%`** of `V7` or `V9` clips share the exact same integer `duration_frames`.

3. **Spatial & Temporal Collision Matrix (`V7` vs. `V9`)**:
   - **Rule 1 (`V7` Full-Screen vs. `V9` Tier B/C, and `V7` PiP vs. `V9` Tier B/C)**: Strictly **mutually exclusive in time**. Never overlap a `V7` Full-Screen photo with any `V9` overlay, or a `V7` Left PiP photo with a `V9` Left-Third Card or Full-Screen Chart. When a sentence names both a person/company and a metric (e.g., *"Elon Musk personally dropping $445 million..."*), schedule a **clause-synced 1–2 visual handoff**: `V7` spans the entity clause (`start_word..entity_end_word`), cutting cleanly to `V9` on the stat clause (`stat_word..sentence_end_word`).
   - **Rule 2 (`V7` Left PiP Photo + `V9` Tier A Top Banner)**: Allowed to overlap only when Left-Side PiP is enabled and `V7` vertical `Tilt` keeps the frame below the top 15% banner zone (`Tilt <= 20`).
   - **Rule 3 (Intra-Track Spacing)**: Ensure zero overlapping clips on `V7` (`next_in >= prev_out`) and zero overlapping clips on `V9`.

---

### PHASE 2: TRACK `V7` — 3-TIER ZERO-AI IMAGE SOURCING, OPAQUE MATTE STAGING & short TRIMMING

1. **Strict Zero-AI Image Policy**:
   - Do **NOT** generate or use AI images under any circumstances. Source 100% real archival, public-domain, Wikipedia infobox, official press-kit/Store, or Wikimedia Commons photographs.

2. **3-Tier Deterministic Sourcing Pipeline + Repeated-Entity Variety (`<proj_dir>/02_Footage/Images/`)**:
   - Query sources in strict priority order using compliant headers (`User-Agent: DaVinciResolveEditorialBot/1.0`) via Python or Windows `curl.exe -sSLf` fallback (which avoids Python OpenSSL certificate failures against Wikimedia):
     - **Tier 1 — Named People, Buildings, Institutions, Cities**: Query the **Wikipedia REST Summary Lead Image API** (`https://en.wikipedia.org/api/rest_v1/page/summary/<Canonical_Title>` $\rightarrow$ `originalimage.source`) to fetch the human-curated infobox hero photo directly.
     - **Tier 2 — Video Games & Software**: Query the **Steam Store API** (`storesearch` $\rightarrow$ `https://store.steampowered.com/api/appdetails?appids=<id>`) for official unwatermarked `1920x1080` `screenshots[].path_full` + `header_image` (automatically skipping screenshot index `0` if it is a review-accolade splash banner).
     - **Tier 3 — General B-Roll, Hardware & Abstract Scenes**: Query Wikimedia Commons using concise 2–3 word `intitle:` queries (`filetype:bitmap intitle:<terms>`) paired with an **explicit title exclusion filter** rejecting `stamp of `, `colnect`, `189`, `190`, `tropenmuseum`, `haer `, `lccn`, `coat of arms`, `flag of `, `svg`, `logo`, `emblem`, `seal of `, `postcard`, `map`, `diagram`, and `blueprint`:
       ```python
       params = {
           "action": "query", "format": "json", "generator": "search",
           "gsrsearch": f"filetype:bitmap intitle:{short_query}",
           "gsrnamespace": 6, "gsrlimit": 8,
           "prop": "imageinfo", "iiprop": "url|dimensions|mime", "iiurlwidth": 1920,
       }
       ```
   - **Repeated-Entity Variety Rule**: If any single game, person, or institution has `> 8` visual beats in one video, supplement Store/Wikipedia photos with official developer press-kit imagery or distinct focal-detail crops — or convert repeat callbacks to `V9` cards — rather than cycling the same ~8 screenshots.
   - Store untouched source files in **`raw/<alpha_slug>.jpg`** and staged Resolve-ready files in **`<alpha_slug>.jpg`** using **strictly digit-free alphabetic slugs** (e.g., `aa_subject_name`, **NEVER numeric digits `[0-9]` anywhere in filenames** so Resolve's sequence detector never treats them as `Type: Video`).

3. **Mandatory Contact-Sheet Visual QA Gate**:
   - Before importing into Resolve, validate every file (`width >= 720` or `>= 600`, `height >= 450` or `>= 600`, decode raster `.jpg`/`.png` cleanly, convert `.webp` via Pillow/FFmpeg), render numbered 4-column thumbnail contact sheets into `<img_qa_dir>/sheet_N.jpg`, and **inspect every contact sheet with `read_file`** to catch bad homonyms, stamps, maps, or cropped heads before editing the timeline.

4. **Idempotent Media Pool Bin `"B-Roll"`, `SetRightOffset` (short Still Fix) & `V7` Placement**:
   - Find or create **`"B-Roll"`** under `root = mp.GetRootFolder()` (checking `root.GetSubFolderList()` first), import verified stills from `img_dir`, and assert `img_mpi.GetClipProperty("Type") == "Still"`.
   - **Read back actual still duration.** At 60p the tested Resolve 21.2.2 configuration returned 300 frames. Check every actual hold and correct it to the approved record duration before adding neighbors.
     ```python
     appended = mp.AppendToTimeline([{
         "mediaPoolItem": img_mpi,
         "startFrame": 0,
         "endFrame": target_dur - 1,
         "mediaType": 1,
         "trackIndex": 7,
         "recordFrame": int(rec_in),
     }])
     item = appended[0]
     cur_dur = int(item.GetDuration())
     if cur_dur != target_dur:
         item.SetRightOffset(int(item.GetRightOffset()) + (cur_dur - target_dur))
     ```
   - For contiguous short still montages, append and `SetRightOffset`-trim each still sequentially one-by-one before applying transitions (`alignment="center"` on touching seams, `"right"` on isolated entry, `"left"` on isolated exit), and batch timeline appends in chunks of **`<= 25` items per MCP call** to stay well under Resolve's 10-second timeout.

5. **Project Settings Scaling, Opaque Full-Screen Matte Staging & Optional Left PiP (`1920x1080` 16:9 AND `1440x1080` 4:3)**:
   - Query timeline resolution dynamically (`tl_w = int(tl.GetSetting("timelineResolutionWidth") or 1920)`, `tl_h = int(tl.GetSetting("timelineResolutionHeight") or 1080)`, `pan_scale = tl_w / 1920.0`).
   - **PROJECT SETTINGS SCALING (`Scaling = resolve.SCALE_USE_PROJECT`)**: Enforce `item.SetProperty("Scaling", resolve.SCALE_USE_PROJECT)` (`0` = `"Project Settings"`) and `Crop* = 0.0` on **every `V7` image** and stage the still on a timeline-sized matte to preserve the intended framing.
   - **Opaque Matte Canvas Staging for Full-Screen Cutaways (Zero Speaker Bleed)**:
     - On `4:3` (`1440x1080`) or `16:9` (`1920x1080`) Full-Screen cutaways (`ZoomX = 1.0`, `ZoomY = 1.0`, `Pan = 0.0`, `Tilt = 0.0`), leaving transparent letterbox/pillarbox margins around `16:9`, `2:1`, or portrait stills allows the speaker's hands, shirt, and mic arm on `aroll_track` (`V5`/`V1`) to poke out behind the photo.
     - Therefore, keep the untouched image in `raw/<slug>.jpg` and stage the Full-Screen `<slug>.jpg` pre-fitted onto an **opaque `tl_w x tl_h` obsidian matte canvas (`#04060A`)** (or subtle darkened blurred backdrop) so `resolve.SCALE_USE_PROJECT` displays 100% of the uncropped image while covering **100%** of the speaker underneath. *(If updating files on disk after Media Pool import, call `mpi.ReplaceClip(staged_path)`.)*
   - **Editorial Triggers for Full-Screen Cutaways**: Use whenever showing visual proof/documents/games/hardware, metaphors/punchlines, dramatic pivots, talking-head breather resets (`> 20–25s` without a full visual break), masking A-roll jump-cuts (when seam lies within `<= 10f`), or wide infrastructure/environments.
   - **Optional Left-Side PiP Overlay (`Scaling = resolve.SCALE_USE_PROJECT`, only when explicitly using PiP)**:
     - Keep `ZoomX = 0.34–0.42`, `Pan = round(-560..-520 * pan_scale)`, `Tilt = 40..100` (clear of center speaker and top Tier A zone). For Full-Screen-only passes, set `0` Left PiP overlays.
   - **Animation (`Dynamic Zoom`) & Per-Project Consistent Transitions**: After setting `Scaling = resolve.SCALE_USE_PROJECT` and `Crop* = 0.0`, apply subtle eased Ken Burns (`item.SetProperty("DynamicZoomEnabled", True)`, `item.SetProperty("DynamicZoomEase", 2)`) on Full-Screen cutaways (or `False` on `< 60f` rapid-fire montage cuts/PiP) and apply one cohesive `10f` (or `4f` on rapid lists) transition style per project via `AddTransition(..., category="simple")`: e.g., `Blur Dissolve`, `Edge Wipe`, `Split`, `Non-Additive Dissolve`, `Center Wipe`, or `Cross Dissolve` (avoid `Push`, `Clock Wipe`, and mirror-tiled `Slide Up`/`Slide Down`/`Zoom In`).

---

### PHASE 3: TRACK `V9` — 3-TIER REMOTION MOTION GRAPHICS & BROADCAST DESIGN SYSTEM

> **CORE DESIGN MANDATE ("DESIGN A VIDEO, NOT A WEBPAGE")**:
> Follow the visual language of premier investigative video essays (**Vox, Bloomberg Originals, Johnny Harris, Financial Times**): one clear focal hero per frame, strict **12–15 word maximum** on cards, tactile multi-layered surfaces, kinetic tabular typography, and spoken-synced spring choreography.

1. **Remotion Project Setup, Copy Hygiene & Video-First Typography (`<mg_dir>/studio/`)**:
   - Build a clean Remotion workspace in `<mg_dir>/studio/` matching timeline resolution dynamically (`width = tl_w`, `height = tl_h` — supporting `1440x1080` 4:3 and `1920x1080` 16:9) and `fps = R_num / R_den`, setting `durationInFrames` directly from Spoken-Span Binding (`rec_out - rec_in`).
   - **Hyphen-Only Remotion `<Composition id>` & Dual Registration (`16:9` + `9:16`)**: Remotion rejects underscores (`_`) in composition IDs (`a-z, A-Z, 0-9, CJK, -` only). In `Root.tsx`, always register BOTH the timeline-resolution composition (`id={sc.comp_id.replace(/_/g, "-")}`, `tl_w x tl_h`) AND `<hyphen-id>-Vertical` (`1080x1920`) from the exact same `scenes.json` so `DVR_Dual_Format_Horizontal_Vertical.md` can render vertical overlays directly into `<mg_dir>/renders_vertical/<comp_id>.mov` on demand.
   - **Strict Copy Hygiene & Citation Rules**:
     - Enforce **`eyebrow.toLowerCase() !== headline.toLowerCase()`** across all Tier B cards (`eyebrow` = category/source e.g. `INDONESIA CONNECTIVITY`, `headline` = metric title e.g. `Internet User Base`).
     - **Ban Meta-Prompt Footer Leakage**: Never render internal spotting notes (`"(PER MONOLOGUE)"`, `"PER SCRIPT"`, `"VERIFIED DATA"`, `"SPEAKER ESTIMATE"`) in card footers. Require concrete broadcast attribution (`"SOURCE: WORLD BANK (2025) & PLN"`, `"SOURCE: MSCI EQUITY CONSULTATION"`).
   - **Editorial Font Pairing (`@remotion/google-fonts` or local `fonts/`)**:
     - *Investigative Obsidian (Tech / Finance / Policy)*: `Space Grotesk` or `Syne` + `Instrument Serif` (italic accents), `JetBrains Mono` / `IBM Plex Mono` (`tabular-nums`), `Inter` / `DM Sans`.
     - *Archival Parchment Desk (History / Humanities / Lecture)*: `Source Serif` + `Inter` over warm parchment (`#F4EFE6`, ink `#1F1B18`, terracotta `#A8422D` or gold `#FFD166` highlights), paired with Remocn's `paper` tier (`paper-wobble`, `handwrite`, `hand-count`, `ink-underline`, `scribble-circle`, `crumple-toss`, `page-turn`, `paper-tear`).
     - Pick **one** visual world per project so all cues cohere.
   - **Broadcast Font Size Minimums (scaled by `tl_w / 1920.0`)**:
     - Hero Stat / Counter: **`96px – 136px`**, `fontWeight: 800`, `letterSpacing: "-0.04em"`, `lineHeight: 0.95`.
     - Primary Headline / Chapter Title: **`52px – 76px`**, `fontWeight: 700`, `letterSpacing: "-0.025em"`, `lineHeight: 1.08`.
     - Sub-Label / Context Callout: **`30px – 40px`**, `fontWeight: 500`.
     - Eyebrow Pill / Source Citation Footer: **`22px – 26px`** (uppercase, `letterSpacing: "0.12em"`, never below `22px`).

2. **3-Tier Layout Zones, Anti-Slop Craft & Kinetic / Diagrammatic Tier C Variety**:
   - **Root Transparency, `1280x720 -> tl_w` Scaling & Container Sizing Gotcha**: Tier A and Tier B MUST render with `backgroundColor: "transparent"` (`background="transparent"` on `@remocn` components) so `aroll_track` (`V5`/`V1`) remains visible underneath. When mounting full-canvas `@remocn` components (authored at `1280x720`), pass `scale={tl_w / 1280}`, unified brand props (`fontFamily`, `ink`, `accent`, `theme`), and elapsed-time tuned `speed`. **Never** drop full-canvas `<AbsoluteFill>` components (`SaidWho`, `Verbed`, `ShareDonut`) directly inside a partial side-panel card (they clip or collapse inside `PaperWobble`'s `display: inline-block`); for side-panel cards, either use layout-native primitives (`PaperWobble` with `style={{ width: "100%", display: "block" }}`, `Handwrite`, `InkUnderline`, `HandCount`, `CrumpleToss` with explicit `width`/`height`) or mount full-canvas components inside a scaled viewport wrapper.
   - **Safe Zones & Responsive `isVertical` Layout (`height > width`)**:
     - **Tier A — Kinetic Top Chapter Banners**: `16:9` (`top: 48px, left: 76px, right: 76px, height: ~130px`); `9:16` (`top: 160px, left: 60px, right: 60px` centered top-safe banner clearing UI overlays).
     - **Tier B — Left-Third / Upper-Safe Kinetic Cards**: `16:9` (`left: 50–72px, top: 150px, width: round(640 * (tl_w / 1920.0))` clear of center speaker); `9:16` (`left: 60px, right: 60px, top: 180px`, mobile-readable type clear of speaker face & right platform buttons).
     - **Tier C — Full-Screen Kinetic Typography & Analytical Scenes (`tl_w x tl_h` / `1080x1920`)**: Horizontal multi-column diagrams in `16:9` switching cleanly to vertical `flexDirection: "column"` stacks in `9:16` rather than cramped bento matrices (`SceneComparisonMatrix`):
       - *Kinetic Typography Posters*: `@remocn/word-pullback`, `@remocn/word-stream`, `@remocn/centered-word-build`, `@remocn/speed-ramp-word`, `@remocn/block-swap`, `@remocn/chunk-stack`, `@remocn/embargo-lift`, `@remocn/bottom-up-letters`.
       - *Data & Structural Scenes*: `SceneAreaCurveChart` / `@remocn/chart-morph`, `SceneTimelineTrack` / `SceneCalendarCutoff`, `SceneScaleDelta` / `@remocn/area-compare` / `@remocn/concentric-scale`, `SceneHierarchyTree`, `SceneWaterfallFlow`, `SceneSystemDiagram` / `@remocn/venn-merge`.
   - **Anti-Slop Surface & Single-Accent Restraint**: Keep 90% of the surface neutral—either obsidian (`#070A11` / `#0D121E` with quiet `@remocn/topo-lines`, `@remocn/flow-field`, `0.04` SVG grids, or low-speed `shader-mesh-gradient`) or warm archival parchment (`#F4EFE6` with subtle `1px` desk border)—set kinetic statements in **sentence case** (never giant ALL-CAPS walls or neon radial glow-blobs behind headings), and apply **one** semantic accent (`#38BDF8`, `#F59E0B`, `#F43F5E`, `#10B981`, or `#A8422D`) strictly to the single hero word, active numeral, `@remocn/squiggle`, `@remocn/scribble-circle`, or `@remotion/rough-notation` mark.

3. **Kinetic Transitions (`<TransitionSeries>`), 8 Motion Principles & Optical Motion Blur**:
   - **Kinetic `<TransitionSeries>` Presentations**: Orchestrate multi-beat Tier C scenes with `@remotion/transitions` + `@remocn/*` lowercase presentation factories—matching camera/velocity moves (`whipPan()`, `pushThrough()`, `focusPull()`, `zoomBlur()`, `lensZoom()`), geometric wipes (`columnSlide()`, `diagonalSplit()`, `bandShift()`, `bandOpen()`, `venetianBlinds()`, `tileWave()`), and tactile cuts (`grainDissolve()`, `flashSweep()`, `beamSweep()`, `lightLeak()`, `paperTear()`, `glitchCut()`) to the narrative beat. Enforce **`sum(scene_durs) - sum(timing.getDurationInFrames({ fps })) === (rec_out - rec_in)`** so overlap transitions never shorten the clip off its timeline span (and mount scene-swap components like `fade-through` / `slide-swap` as scenes, never inside `presentation={...}`).
   - **8 Motion Principles, Word-Synced `enterAtFrame` & Motion Blur**:
     - Animate via `useCurrentFrame()` + `interpolate()` / `spring()` (`output: "perceptual-scale"` on `scale`; zero CSS transitions; `@remotion/random` instead of `Math.random()`).
     - Use `1–3f` micro-anticipation wind-ups (`<= 1.08` capped overshoot), **`3–5f` overlapping sibling staggers** (eyebrow leads $\rightarrow$ hero numeral/word lands via `tabular-nums` / `@remocn/slot-machine-roll` / `@remocn/staggered-fade-up` $\rightarrow$ caption settles), per-item **`enterAtFrame = item_word.rec_f - clip.rec_in`** spoken-word sync, live hold micro-motion (`@remocn/squiggle` / `@remocn/trim-burst`), and optical `@remocn/blur-out-up` exits before `next_clause_first_word`.
     - **Zero-Spoiler Progressive Sub-Beat Rule**: Never reveal a statistic, percentage breakdown, quote attribution, or secondary image on frame `0` before the speaker says it. Gate every sub-beat with its own word-anchored local frame (`beatFrame = word.rec_f - cue.start`) wrapped in `<Sequence from={beatFrame} layout="none">`. If a stock `@remocn` chart (e.g., `ShareDonut`) would spoil the final hero figure upfront instead of building sequentially, build a custom beat-driven SVG in the same palette that progresses through each spoken clause (e.g., empty ring → `>50% Asia` → `22% India` → `35% China`).
     - **Spatial Annotation Calibration & Contrast Rule**: For coordinate-targeted markers (`ScribbleCircle`, `InkArrow`, magnifying lens) over archival paintings or photos, measure the target on the framed still first (never guess coordinates blind), verify on a still *after* the stroke finishes (`scribbleAt + 35f`), and enforce figure-ground contrast over busy/warm oil paintings using luminous ink (e.g., `#FFD166` gold) + dark `drop-shadow` + an optional radial spotlight dim (`rgba(15, 12, 10, 0.56)`) clipped strictly to the image bounds.
     - Wrap high-velocity kinetic typography, whip entrances, and fast card moves in **`<HtmlInCanvasMotionBlur width={width} height={height} samples={6} shutterAngle={180}>`** (`@remotion/motion-blur`).
   - **Proportional Chart Math**: Compute every SVG bar/line vertex mathematically from true data values:
     $$Y_{\text{px}} = Y_{\text{bottom}} - \left(\frac{\text{Value} - \text{Val}_{\min}}{\text{Val}_{\max} - \text{Val}_{\min}}\right) \times \text{ChartHeight}$$

4. **Multi-Beat Still QA, Pre-Bundled ProRes 4444 `.mov` Rendering (`--gl=angle`) & Batched `V9` Insertion**:
   - **Multi-Beat Review Stills (`reviewFrames[]`)**: Before batch ProRes rendering, render `reviewFrames: number[]` PNG stills via `renderStill` (`gl: 'angle'`) for every multi-beat cue: (1) *before* the first breakdown, (2) on each spoken sub-beat after settle, and (3) *after* any coordinate annotation completes (`scribbleAt + 35f`). Inspect with `read_file`.
   - **Pre-Bundle Once Per Studio (`--gl=angle` Mandatory for WebGL Shaders/Effects)**: Set `Config.setChromiumOpenGlRenderer("angle")` in `remotion.config.ts` and pass `--gl=angle` on CLI renders (`image-format=png`, `pixel-format=yuva444p10le`, `codec=prores`, `prores-profile=4444`), run **`npx remotion bundle src/index.ts`** once into `build/`, and render every clip from `build/` (`npx remotion render build <hyphen-id> "<mg_renders_dir>/<comp_id>.mov" --gl=angle ...`) so `@remocn/gsh` shader grounds never render black and per-clip Webpack overhead is eliminated.
   - **Windows Re-Render Lock Rule**: On Windows, DaVinci Resolve holds an OS file lock on any linked `.mov`. Before overwriting an existing cue `.mov`, first delete that clip from the timeline track and Media Pool bin (or render to `<comp_id>_v2.mov` and call `mpi.ReplaceClip(...)`) to avoid `EPERM` rename failures.
   - Find/create **`"Motion Graphics"`** in the Media Pool, import `.mov` files in **batches of `<= 12` per MCP `run_script` call** (to stay under Resolve's 10s MCP timeout), set `mov_mpi.SetClipProperty("Alpha mode", "Straight")` for PNG-backed ProRes 4444 alpha exports, and append onto **Video Track 9 (`V9`)** in **batches of `<= 25` items per call** (`mediaType: 1`, `startFrame: 0`, `endFrame: total_frames - 1`, `recordFrame: clip.rec_in`).

---

### PHASE 4: PROTOTYPE & FINAL VISUAL QA GATE + CHAPTERS

1. **Prototype & Full Visual Verification**:
   - Export timeline stills via `proj.ExportCurrentFrameAsStill(...)` across representative `V7` stills (checking `SCALE_USE_PROJECT`, zero cropped heads, opaque matte hiding `V5`/`V1` speaker movement underneath) and `V9` Tier A / B / C overlays (verifying alpha compositing *above* `grade_track`, `4:3`/`16:9` speaker clearance, crisp typography, and zero `eyebrow == headline` or meta-footer artifacts), and inspect all exported JPGs with `read_file`.
   - Assert zero intra-track overlaps on `V7`/`V9`, `0` cross-track overlaps between `V7` Full-Screen stills and `V9`, and confirm `grade_track` (`V8`/`V6`) remains untouched.

2. **Timeline Chapter Markers & YouTube Timestamps**:
   - **Preserve Existing `Blue` Shorts Chapter Markers** if present (`tl.GetMarkers()`). Add Tier A act markers only at missing act starts (or in distinct marker color if already populated with `Blue` Shorts chapters), offsetting by `- tl.GetStartFrame()`.
   - Save clean `MM:SS - Title` YouTube chapters to `<proj_dir>/01_Docs/<stem>_youtube_chapters.txt` (or `<proj_dir>/youtube_chapters.txt` in legacy layouts) and a unified `<proj_dir>/01_Docs/<stem>_visual_spotting_sheet.md`.
