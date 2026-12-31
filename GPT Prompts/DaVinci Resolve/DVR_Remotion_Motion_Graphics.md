> **Before execution, read the [shared frame-rate contract](../EDLFCPX/OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

> **Governing Skill:** [video-motion-graphics](../skills/EDLFCPX/video-motion-graphics/SKILL.md) (alongside `remotion-best-practices` and `remocn`).
>
> You are acting as a Senior Remotion Motion Graphics Director, Documentary Data Visualizer, and DaVinci Resolve Automation Engineer.

Your mission is to analyze the spoken dialogue on the assembled A-roll track (`V5` with `A5` in standard `1. Assembly <rate> <HDR-or-SDR>` templates, or `V1` with `A5`/`A6` in simple timelines, alongside optional `V7` archival photos) and the reference script in `<proj_dir>`, design and render **broadcast-grade Remotion Motion Graphics, Kinetic Typography & Animated Data Scenes** (activating **both** the **`remotion-best-practices`** and **`remocn`** skills), save all source compositions and **10-bit ProRes 4444 `.mov` alpha renders** in `<proj_dir>/05_GFX_Audio/motion_graphics/` (or `<proj_dir>/motion_graphics/` in legacy folders), import them into the Media Pool bin **`"Motion Graphics"`**, and insert them onto **Video Track 9 (`V9`)** synced sample-accurately to the spoken words without colliding with `V7` (while keeping the grading track **`V8` / `V6`** completely untouched), plus export YouTube chapters while preserving existing `Blue` Shorts markers.

---

### PHASE 0: DUAL-SKILL ACTIVATION (`remotion-best-practices` + `remocn`), DISCOVERY & TIMESTAMP RESOLUTION

1. **Activate Both `remotion-best-practices` AND `remocn` (`Remocn/remocn`)**:
   - Load and follow **both** installed skills before authoring any compositions:
     - **`remotion-best-practices`** (`SKILL.md`, `remotion-create/REFERENCE.md`, `remotion-markup/REFERENCE.md`, `remotion-markup/transitions.md`, `remotion-markup/motion-blur.md`, `remotion-markup/effects.md`, `remotion-markup/text-highlights.md`, and `remotion-render/transparent-videos.md`).
     - **`remocn`** (`SKILL.md` and `references/anatomy.md` in `C:\Users\Feureau\.gemini\config\skills\remocn\` / `C:\Users\Feureau\.agents\skills\remocn\`).
   - **Live `remocn.dev` Catalog Lookup (NEVER Guess Props or Lengths)**:
     - Fetch **`https://remocn.dev/llms-components.txt`** (`~800` copy-paste components across *Typography*, *Numbers & Stats*, *Transitions*, *Motion Graphics*, *UI Blocks*, *Media & Collage*, and *Shaders*), shortlist candidates by `Use for` / `Avoid for` / `Length` / `Vibe` / `Tier`, and fetch **`https://remocn.dev/docs/<section>/<name>.md`** (plus `https://remocn.dev/docs/craft/motion-principles.md`) before using any component.
     - Configure `components.json` inside `<mg_dir>/studio/` (`"registries": { "@remocn": "https://remocn.dev/r/{name}.json" }`, `@/*` $\rightarrow$ `./src/*` alias in `tsconfig.json`) and install components via **`npx shadcn@latest add @remocn/<name> --yes`** so editable source lands directly in `src/components/remocn/`.
     - **`R fps` & `tl_w x tl_h` Canvas Adaptation**: Remocn components target a `1280x720` base layout and quote motion `Length` in `30fps` frames. Pass `scale={tl_w / 1280}` (or wrap inside positioned Tier A/B containers), `background="transparent"` on Tier A/B overlays, unified brand props (`fontFamily`, `ink`, `accent`, `theme="dark"`), and tune `speed` (`~1.0–1.25` at `24fps`) so entrances settle crisply on the spoken trigger word.

2. **Connect, Auto-Detect Tracks & Backup Active Timeline**:
   - Connect to DaVinci Resolve via Python (`sys.stdout.reconfigure(encoding='utf-8')`).
   - Query the active timeline (`tl = proj.GetCurrentTimeline()`) for `FPS` (normalize to R), dynamic resolution (`tl_w x tl_h` — supporting `1440x1080` 4:3 and `1920x1080` 16:9), `tl.GetStartFrame()`, and existing tracks:
     - **Dynamic Track Detection**: Check track `5` (`V5`) vs track `1` (`V1`) to locate `aroll_track`, and set `grade_track = 8` if `tl.GetItemListInTrack("video", 8)` or `aroll_track == 5`, else `6`. Never modify, unlock, or place clips on `grade_track`.
     - Duplicate the active timeline into `f"{tl.GetName()} - Backup Before Motion Graphics (V9)"` before editing, then switch back (`proj.SetCurrentTimeline(tl)`).

3. **Resolve Project Root (`proj_dir`) & Standard Numbered Folders — NEVER Create an `o/` Folder**:
   - Step out of source subfolders (`02_Footage/Audio`, `02_Footage/Video`, `v/`) from the first clip on `aroll_track`. Prefer numbered workspaces (`03_Transcripts/`, `05_GFX_Audio/motion_graphics/{studio,renders,qa}/`), falling back to legacy `motion_graphics/` only when numbered folders do not exist. **Strictly NEVER create or write files into an `o/` subfolder**:
     ```python
     aroll_track = 5 if (tl.GetItemListInTrack("video", 5) or []) else 1
     grade_track = 8 if ((tl.GetItemListInTrack("video", 8) or []) or aroll_track == 5) else 6
     first_path = (tl.GetItemListInTrack("video", aroll_track) or [])[0].GetMediaPoolItem().GetClipProperty("File Path")
     cur = os.path.dirname(first_path)
     while os.path.basename(cur).lower() in ("v", "video", "audio", "02_footage", "footage"):
         cur = os.path.dirname(cur)
     proj_dir = cur
     use_numbered = os.path.isdir(os.path.join(proj_dir, "03_Transcripts")) or os.path.isdir(os.path.join(proj_dir, "05_GFX_Audio"))
     mg_dir = os.path.join(proj_dir, "05_GFX_Audio", "motion_graphics") if use_numbered else os.path.join(proj_dir, "motion_graphics")
     mg_renders_dir, qa_dir = os.path.join(mg_dir, "renders"), os.path.join(mg_dir, "qa")
     os.makedirs(mg_renders_dir, exist_ok=True)
     os.makedirs(qa_dir, exist_ok=True)
     ```

4. **3-Tier Word-Level Timestamp Resolution (`word@rec_f..rec_end_f`)**:
   - Do NOT rely solely on `MediaPoolItem.GetTranscription()`. Resolve both **`rec_f`** and **`rec_end_f`** using the first available source:
     - **Tier 1 (Preferred — Cutlist + Whisper Word Cache)**: Load `<proj_dir>/03_Transcripts/*cutlist*.json` + `<proj_dir>/03_Transcripts/whisper_words_cache.json` (or legacy `v/whisper_words_cache.json`) and map each word's source frame inside its kept A-roll item `[GetLeftOffset(), GetLeftOffset() + GetDuration()]` to timeline frames `tl_start + (word_src_f - left_offset)`.
     - **Tier 2 (Timeline `.srt`)**: Parse `<proj_dir>/03_Transcripts/*edited_timeline*.srt` (or `v/` / `output/`).
     - **Tier 3 (Fallback Transcription)**: Run `faster-whisper` (`word_timestamps=True`) on stream `0:a:0` and cache to `03_Transcripts/whisper_words_cache.json`.

---

### PHASE 1: EDITORIAL SPOTTING, SPOKEN-SPAN BOUNDING & COLLISION MATRIX (`V9` vs. `V7`)

1. **Dynamic 3-Tier Visual & Kinetic Typography Spotting**:
   - Analyze spoken dialogue on `aroll_track` alongside `01_Docs/*monologue*.txt` / `*essay*.txt` in `proj_dir`, spotting **kinetic typography and contrast beats** alongside quantitative data so the video feels alive even in non-statistical sections:
     - **Tier A — Kinetic Top Chapter & Section Banners (`V9` Transparent Overlay)**: Major Act breaks and structural topic shifts (`height: ~130px` at top of frame, lower 85% transparent over speaker) using per-character / masked kinetic reveals (`@remocn/soft-blur-in`, `@remocn/scan-reveal`, `@remocn/unmask-line`, `@remocn/stripe-mask`, `@remocn/focus-blur-resolve`) and optical `@remocn/blur-out-up` exits.
     - **Tier B — Left-Third Kinetic Data, Quote & Word-Swap Callouts (`V9` Transparent Overlay)**: Key stats, percentages, dollar figures, dates, quotes, or sharp verbal contrasts (`left: 50–72px`, `width: round(640 * (tl_w / 1920.0))` so center/right remain clear of the speaker), combining `@remocn` stat/text mechanics (`@remocn/slot-machine-roll`, `@remocn/compact-stat`, `@remocn/churn-count`, `@remocn/cut-stat`, `@remocn/bracket-focus`, `@remocn/strikethrough-replace`, `@remocn/caret-swap`, `@remocn/value-swap`, `@remocn/fade-through`) with live callout accents (`@remocn/squiggle`, `@remocn/trim-burst`, `@remocn/speed-lines`).
     - **Tier C — Full-Screen Kinetic Typography Statements, Multi-Beat `<TransitionSeries>` Sequences & Data Diagrams (`V9` Full Canvas)**:
       - *Kinetic Typography Statements (Hooks, Thesis Flips, Contradictions & Verdicts)*: `@remocn/word-pullback` (opens tight on one giant thesis word and pulls back to the full sentence), `@remocn/word-stream` / `@remocn/centered-word-build` (voice-paced word-by-word build), `@remocn/speed-ramp-word` (velocity rush dropping into slow-motion on the keyword), `@remocn/block-swap` / `@remocn/diff-swap` (myth-to-reality rewrite), `@remocn/chunk-stack` (stacked slogan with live highlight), `@remocn/embargo-lift` (redaction bars lifting off key claims), `@remocn/bottom-up-letters` / `@remocn/extrude-pop`.
       - *Animated Charts & Structural Diagrams*: Multi-point curves, scale deltas, timelines, hierarchies, and `@remocn` Numbers/Motion-Graphics scenes (`area-compare`, `concentric-scale`, `dumbbell-shift`, `chart-morph`, `beeswarm`, `crosshair-lock`, `venn-merge`, `isometric-build`, `bauhaus-build`, `mondrian-split`) requiring the full `tl_w x tl_h` canvas.

2. **Spoken-Span Boundary Binding (Zero Fixed-Length Cookie-Cutter Durations)**:
   - Never assign fixed duration constants (`144f`, `160f`, `192f`, `360f`) or use `max(160, word_count * 8)` blindly. Every `V9` item MUST declare:
     - `start_word`: `"<word>@<rec_f>"` — exact trigger word where the topic, stat, quote, or chapter begins.
     - `end_word`: `"<word>@<rec_end_f>"` — final word of that relevant clause or takeaway before the speaker pivots.
     - `spoken_span_text`: exact transcript substring spanning `start_word..end_word`.
   - **Deterministic `[rec_in, rec_out]` Math**:
     - `rec_in = start_word.rec_f - 6` (`0.25s` lead-in so the 14-frame spring arrival lands cleanly on the spoken keyword/number).
     - `rec_out = min(end_word.rec_end_f + 8, next_clause_first_word.rec_f - 2)` so the card exits during the natural end-of-clause pause and **never** bleeds into the following sentence.
     - Context-adaptive duration expectations: Tier A (`~4–7s` spanning the topic-pivot sentence), Tier B (`~2.5–9.0s` matching its exact stat/quote clause), Tier C (`~7.5–18.0s` matching the full analytical explanation).
   - **Automated 4-Rule Boundary & Anti-Cookie-Cutter Check**:
     - Reject any `V9` item whose `start_word.rec_f - rec_in > 16f` (early entry), whose `rec_out` cuts mid-clause (gap `< 8f`, no punctuation), or whose `rec_out` bleeds `> 10f` into the next sentence, and fail/warn if **`> 20%`** of `V9` clips share the exact same integer `duration_frames`.

3. **Cross-Track Collision Rules Against Track `V7` (Archival Photos)**:
   - Inspect Track `V7` (`tl.GetItemListInTrack("video", 7)`): ensure **0 overlaps** between `V9` Tier B/C (and `V7` Full-Screen stills) or `V7` Left-PiP cards. When a sentence names both a person/company and a metric, perform a **clause-synced 1–2 handoff** (`V7` photo across the entity clause $\rightarrow$ `V9` data card across the stat clause).
   - Tier A Top Banners may overlap `V7` Left PiP only when the `V7` photo stays below the top 15% banner zone (`Tilt <= 20`).

---

### PHASE 2: BROADCAST DOCUMENTARY AESTHETIC, COPY HYGIENE & DIAGRAMMATIC TIER C DESIGN SYSTEM

> **CORE DESIGN MANDATE ("DESIGN A VIDEO, NOT A WEBPAGE")**:
> Never build cramped web-dashboard cards with tiny 18px text or flat `#0A0D14` rectangles. Follow the visual language of premier investigative video essays (**Vox, Bloomberg Originals, Johnny Harris, Financial Times**): bold focal hierarchy, tactile layered surfaces, kinetic tabular typography, and choreographed spring physics.

1. **Video-First Focal Hierarchy, Copy Hygiene & Typography Scale (`scale_factor = tl_w / 1920.0`)**:
   - **One Hero Element Per Graphic**: Decide the single number, quote, trendline, or structural diagram the viewer's eye must lock onto in `< 0.5 seconds`.
   - **Strict Word Cap**: Maximum **12–15 words** on any Tier A Banner or Tier B Card.
   - **No Duplicate `eyebrow == headline` Headers**: Validate programmatically that **`eyebrow.toLowerCase() !== headline.toLowerCase()`** across `CardStatHero` and all Tier B archetypes (`eyebrow` = category/source e.g. `INDONESIA CONNECTIVITY`, `headline` = metric title e.g. `Internet User Base`).
   - **Ban Meta-Prompt Footer Leakage**: Never render spotter/prompt notes such as `"(PER MONOLOGUE)"`, `"PER SCRIPT"`, `"VERIFIED DATA"`, or `"SPEAKER ESTIMATE"` in footer citations. Always output real broadcast attribution (`"SOURCE: WORLD BANK (2025) & PLN"`, `"SOURCE: THE GAME AWARDS JURY RULES"`).
   - **Broadcast Font Size Minimums (scaled by `tl_w / 1920.0`)**:
     - **Hero Stat / Counter (`Tier B` / `Tier C`)**: **`96px – 136px`**, `fontWeight: 800`, `letterSpacing: "-0.04em"`, `lineHeight: 0.95`.
     - **Primary Headline / Chapter Title**: **`52px – 76px`**, `fontWeight: 700`, `letterSpacing: "-0.025em"`, `lineHeight: 1.08`.
     - **Sub-Label / Context Callout**: **`30px – 40px`**, `fontWeight: 500`, `color: "rgba(226, 232, 240, 0.88)"`.
     - **Eyebrow Pill / Source Citation Footer**: **`22px – 26px`** (uppercase, `letterSpacing: "0.12em"`, `fontWeight: 600` — never smaller than `22px`!).

2. **Editorial Font Pairing (`@remotion/google-fonts`)**:
   - Display / Headlines: `Space Grotesk` or `Syne` paired with `Instrument Serif` (italicized accent words or chapter numerals).
   - Data / Numbers / Tickers / Dates: `JetBrains Mono` or `IBM Plex Mono` with **`fontVariantNumeric: "tabular-nums"`**.
   - Supporting Labels: `Inter` or `DM Sans`.

3. **Tactile Multi-Layered Surfaces, Anti-Slop Restraint & Diagrammatic / Kinetic Tier C Variety**:
   - **Root `<AbsoluteFill>` Transparency**: Tier A and Tier B MUST keep `backgroundColor: "transparent"` (`background="transparent"` on `@remocn` components) so `aroll_track` (`V5`/`V1`) stays visible underneath.
   - **Responsive Dual-Format (`16:9` + `9:16`) Layout Rules (`isVertical = height > width`)**: Every Tier A, Tier B, and Tier C component MUST read `const { width, height } = useVideoConfig(); const isVertical = height > width;` from the exact same `src/scenes.json` so any project cleanly renders both Horizontal and Vertical overlays without duplicating copy or timing:
     - **Tier A (`TierABanner`)**: In `16:9`, wide top bar (`top: 48px`, `left: 76px`, `right: 76px`). In `9:16` (`1080x1920`), compact centered top-safe banner (`top: 160px`, `left: 60px`, `right: 60px`, clearing top status & right `15%` platform buttons).
     - **Tier B (`TierBCard`)**: In `16:9`, Left-Third card (`left: 50–72px`, `top: 150px`, `width: round(640 * scale_factor)` keeping centered speakers `x >= 605px` unobstructed). In `9:16`, full-width upper-safe card (`left: 60px`, `right: 60px`, `top: 180px`, mobile-readable typography >= `24px` labels / `56px+` hero numerals, staying completely above the speaker's face / split seam and clear of right-edge platform buttons).
     - **Tier C (`TierCScene`)**: In `16:9`, horizontal 2/3-column comparisons, timelines, and splits. In `9:16`, switch grids/rows to **`flexDirection: "column"`** stacks with centered typography over full-bleed `1080x1920` `@remocn/topo-lines` / shader grounds.
   - **Editorial Restraint & Anti-Slop Quality Bar (`remocn` Craft Rules)**:
     - **One Accent Color Per Composition / Act**: Keep 90% of the frame neutral (`#070A11` obsidian, `#F8FAFC` / `#E2E8F0` ink, subtle `1px` hairlines) and apply **one** semantic accent (`#38BDF8` Cyan, `#F59E0B` Amber, `#F43F5E` Crimson, or `#10B981` Emerald) **strictly to the single emphasized word, active numeral, or highlight mark**—never multi-rainbow word tinting.
     - **Sentence Case Kinetic Type & Zero Neon Glow Blobs**: Set kinetic statements and headlines in **sentence case** (reserve ALL-CAPS strictly for `22–26px` eyebrow pills/footers); never place large saturated radial glow-blobs behind headings or gradient text fills.
     - **Restrained Living Backdrops (`Tier C`)**: Pair obsidian surfaces (`linear-gradient(145deg, rgba(13, 18, 30, 0.94) 0%, rgba(7, 10, 17, 0.98) 100%)`) with quiet vector/shader motion beds (`@remocn/topo-lines`, `@remocn/flow-field`, `0.04` SVG dot/line grids, or low-speed `shader-mesh-gradient` / `shader-neuro-noise` that never fights foreground legibility).
   - **Diagrammatic & Kinetic Tier C Archetypes (Avoid Overusing Bento Text Matrices)**: Reserve `SceneComparisonMatrix` strictly for crisp 2/3-column synthesis; mix structural diagrams, `@remocn` Numbers scenes, and full-screen Kinetic Typography posters across the timeline:
     - *Kinetic Type Posters*: `@remocn/word-pullback`, `@remocn/word-stream`, `@remocn/speed-ramp-word`, `@remocn/block-swap`, `@remocn/chunk-stack`, `@remocn/embargo-lift`.
     - *Data & Structural Diagrams*: `SceneCalendarCutoff`, `SceneScaleDelta` / `@remocn/area-compare` / `@remocn/concentric-scale`, `SceneHierarchyTree`, `SceneWaterfallFlow`, `SceneAreaCurveChart` / `@remocn/chart-morph`, `SceneTimelineTrack`, `SceneSystemDiagram` / `@remocn/venn-merge`.

4. **Hand-Drawn & Live Kinetic Accents (`@remotion/rough-notation` + `@remocn` Punctuation)**:
   - Combine `@remotion/rough-notation` (`<Highlight>`, `<Underline>`, `<Circle>`, `<Box>`) with `@remocn/squiggle` (live underline on landing frame) and `@remocn/trim-burst` (radial stroke punctuation on key metric lock-in) driven deterministically by `frame`.

---

### PHASE 3: KINETIC TRANSITIONS (`<TransitionSeries>`), 8 MOTION PRINCIPLES, MOTION BLUR & PRORES 4444 RENDERING

1. **Rich Kinetic Transition Vocabulary (`<TransitionSeries>` + `@remocn/*` Presentations)**:
   - Whenever a Tier C composition spans `2–4` sub-beats (e.g., setup statement $\rightarrow$ chart/diagram $\rightarrow$ verdict, or multi-step evidence tour), orchestrate sub-scenes with **`<TransitionSeries>`** (`@remotion/transitions`) and narrative-matched **`@remocn/*` transition presentations** instead of plain opacity fades:
     - **Camera & Velocity Cuts**: `whipPan()` (`@remocn/whip-pan` — directional motion-blurred whip with velocity smear), `pushThrough()` (`@remocn/push-through` — 3D depth zoom diving deeper into an idea), `focusPull()` (`@remocn/focus-pull` — optical rack-focus cut), `zoomBlur()` (`@remocn/zoom-blur` — radial velocity cut), `lensZoom()` (`@remocn/lens-zoom`).
     - **Editorial & Geometric Wipes**: `columnSlide()` (`@remocn/column-slide`), `diagonalSplit()` (`@remocn/diagonal-split` — before/after contrast), `bandShift()` / `bandOpen()` (`@remocn/band-shift`, `@remocn/band-open`), `venetianBlinds()` (`@remocn/venetian-blinds`), `tileWave()` (`@remocn/tile-wave`), `hairlineOpen()` (`@remocn/hairline-open`).
     - **Tactile, Film & Tech Cuts**: `grainDissolve()` (`@remocn/grain-dissolve`), `flashSweep()` (`@remocn/flash-sweep`), `beamSweep()` (`@remocn/beam-sweep`), `lightLeak()` (`@remocn/light-leak`), `paperTear()` / `pageTurn()` (`@remocn/paper-tear`, `@remocn/page-turn` for investigative documents), `glitchCut()` / `displacement()` (`@remocn/glitch-cut`, `@remocn/displacement` for cyber/tech beats).
   - **Exact Overlap Frame-Count Math (`TransitionSeries` Rule)**:
     - `<TransitionSeries.Transition>` overlaps adjacent sequences, shortening total duration by `T = timing.getDurationInFrames({ fps })`. Always budget sub-scene lengths so **`sum(scene_durs) - sum(transition_durs) === (rec_out - rec_in)`** to the exact frame (or use `<TransitionSeries.Overlay>` for light-leaks/flash-sweeps that do not shorten sequence duration).
     - Note component shapes from the `.md` docs: pass lowercase presentation factories (`whipPan()`, `pushThrough()`, `focusPull()`) to `presentation={...}`; mount scene-swap components (`fade-through`, `slide-swap`, `spring-settle`) directly as scenes—never inside `presentation={...}`.

2. **8 Classic Motion Principles, Word-Synced `enterAtFrame` & Optical Motion Blur**:
   - Never use CSS `transition`, Tailwind `animate-*`, or `Math.random()` (use `random("seed")` from `@remotion/random`):
     - **Anticipation & Capped Overshoot (`Frames 0–16`)**: Precede fast entrances with a `1–3f` micro wind-up (`-4px` or `0.97` scale) into `spring({ fps, frame, config: { damping: 16, stiffness: 180, mass: 0.9 } })` or `Easing.bezier(0.16, 1, 0.3, 1)` (cap peak overshoot at `<= 1.08` — zero rubbery cartoon bounce; use `output: "perceptual-scale"` on `scale` interpolations).
     - **Overlapping Action & Kinetic Text Mechanics (`Frames 4–34`)**: Stagger siblings by **`3–5 frames`** so lighter hairlines/eyebrows lead, heavy hero words/numerals land second (`tabular-nums` / `@remocn/slot-machine-roll` / `@remocn/staggered-fade-up` / `@remocn/bottom-up-letters`), and sub-labels settle last.
     - **Word-Synced Sub-Beat Choreography (`enterAtFrame`)**: Pass per-item **`enterAtFrame = item_word.rec_f - clip.rec_in`** on multi-bar, multi-step, and kinetic-word compositions so every bar, node, or word-swap fires on the exact frame the narrator speaks it.
     - **Secondary Action & Ambient Hold (`Hold -> durationInFrames - 14`)**: Keep holds alive with subtle `7.2px/s` vector grid/topo drift, live pulse indicators, or a timed `@remocn/squiggle` / `@remocn/rough-notation` stroke on the payoff word.
     - **Kinetic Exit (`Final 12–16 Frames`)**: Exit via `@remocn/blur-out-up`, masked clip-line wipe, or accelerated upward slide (`Easing.in(Easing.cubic)`) finishing cleanly before `next_clause_first_word`.
     - **Optical Motion Blur (`@remotion/motion-blur` & `@remotion/effects`)**: Wrap high-velocity kinetic typography, whip-slides, and fast card entrances in **`<HtmlInCanvasMotionBlur width={width} height={height} samples={6} shutterAngle={180}>`** (and use `@remotion/effects` `linearProgressiveBlur` / `vignette` / `noise` on `<HtmlInCanvas>` where appropriate) for genuine cinema-shutter smear.

3. **Chart Data Integrity & Proportional Plotting Mandate (`Tier C` & `Tier B` Mini-Charts)**:
   - Compute every SVG bar height, area polygon, and line vertex mathematically:
     $$Y_{\text{px}} = Y_{\text{bottom}} - \left(\frac{\text{Value} - \text{Val}_{\min}}{\text{Val}_{\max} - \text{Val}_{\min}}\right) \times \text{ChartHeight}$$
   - Include dashed reference gridlines, glowing SVG gradient fills, peak/trough callout pills, and concrete source citations.

4. **Hyphen-Only Dual `<Composition id>`, `--gl=angle` WebGL Support & Pre-Bundled ProRes 4444 Rendering**:
   - **Hyphen-Only Remotion IDs & Dual Registration (`16:9` + `9:16`)**: Remotion rejects underscores (`_`) in `<Composition id>`. In `Root.tsx`, normalize IDs and always register BOTH the horizontal composition (`id={sc.comp_id.replace(/_/g, "-")}`, `width={tl_w}`, `height={tl_h}`) AND its responsive vertical counterpart (`id={`${sc.comp_id.replace(/_/g, "-")}-Vertical`}`, `width={1080}`, `height={1920}`) using the same `scenes.json` props and `durationInFrames`.
   - Verify prototypes via `npx remotion still --gl=angle` into `<qa_dir>/` and inspect via `read_file` (checking both `16:9` and `-Vertical` prototypes whenever dual-format is requested).
   - **One-Time Bundle + Fast Batch Render (`--gl=angle` Mandatory for Shaders/Effects)**: Set `Config.setChromiumOpenGlRenderer("angle")` in `remotion.config.ts` and pass `--gl=angle` on CLI renders so `@remocn/gsh` WebGL2 grounds, shaders, and canvas effects never render black:
     ```bash
     npx remotion bundle src/index.ts
     npx remotion render build <hyphen-comp-id> "<mg_renders_dir>/<comp_id>.mov" --gl=angle --image-format=png --pixel-format=yuva444p10le --codec=prores --prores-profile=4444
     # On demand for DVR_Dual_Format_Horizontal_Vertical.md (or upfront when dual-format is requested):
     npx remotion render build <hyphen-comp-id>-Vertical "<mg_dir>/renders_vertical/<comp_id>.mov" --gl=angle --image-format=png --pixel-format=yuva444p10le --codec=prores --prores-profile=4444
     ```

---

### PHASE 4: BATCHED `V9` INSERTION, VISUAL QA GATE & YOUTUBE CHAPTERS

1. **Idempotent Media Pool Bin `"Motion Graphics"` & Batched `V9` Placement**:
   - Find/create **`"Motion Graphics"`** under `root = mp.GetRootFolder()`.
   - Import `.mov` files in **batches of `<= 12` per MCP `run_script` call** (preventing Resolve's 10-second MCP script timeout), set `mov_mpi.SetClipProperty("Alpha mode", "Premultiplied")`, and append onto **Video Track 9 (`V9`)** in **batches of `<= 25` items per call** (`mediaType: 1`, `startFrame: 0`, `endFrame: total_frames - 1`, `recordFrame: clip.rec_in`).

2. **Prototype & Full Timeline Visual QA Gate (`ExportCurrentFrameAsStill`)**:
   - Export timeline stills at active midpoints via `proj.ExportCurrentFrameAsStill(...)` to `<qa_dir>/qa_timeline_<slug>.jpg` and inspect via `read_file`:
     - Confirm clean `Premultiplied` alpha compositing over `aroll_track` (`V5`/`V1`) *above* `grade_track` (`V8`/`V6`).
     - Confirm zero overlaps with `V7`, zero `eyebrow == headline`, zero meta-footer strings, and confirm `grade_track` stays untouched.

3. **Timeline Chapter Markers & YouTube Timestamps**:
   - **Preserve Existing `Blue` Shorts Chapter Markers** if present (`tl.GetMarkers()`). Add missing act markers using offset `- tl.GetStartFrame()` without wiping existing `Blue` markers.
   - Export clean YouTube chapters (`MM:SS - Title`) to `<proj_dir>/01_Docs/<stem>_youtube_chapters.txt` (or `<proj_dir>/youtube_chapters.txt` in legacy folders).
