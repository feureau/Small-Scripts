> **Before execution, read the [shared frame-rate contract](OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

# Remotion motion graphics for an edited timeline
> **Governing Skill:** [video-motion-graphics](../skills/EDLFCPX/video-motion-graphics/SKILL.md)
> **Required workflow** — Read the [shared Resolve interchange and speech safeguards](OTIO_Resolve_Interoperability.md) before execution. Reconcile the reviewed presenter and current insert timing before rendering. Honor reserved graphics cues and recheck all affected renders after changes. This takes precedence over conflicting defaults below.


Use this workflow when the creator asks for motion graphics, kinetic typography, or animated image sequences. Start from an edited timeline with continuous narration. The workflow produces a project-local Remotion studio, a timecoded cue sheet, and separate video-only graphics clips ready to place in Resolve.

Use the [one-timeline 1080p layout and shared bins](../DaVinci%20Resolve/DVR_Timeline_Assembly_From_Plan.md#single-timeline-resolve-delivery) for motion graphics on monologue and partial-B-roll edits. Use the target `-bot` dimensions only when 100% checkerboard is also approved.

> **Required shared engine & preflight:** Read [ENVIRONMENT_AND_ENGINE.md](ENVIRONMENT_AND_ENGINE.md) and the [shared speech editing, timing and verification contract](OTIO_Shared_Speech_Editing_Engine.md) before execution. Always invoke system Python directly (`C:\Users\Feureau\AppData\Local\Programs\Python\Python313\python.exe` — never bare `python`/`py`, `.venv`, `conda`, `uv`, or `--target`) with `HF_HOME=F:\Program Files\AI\hf_cache` and `HF_HUB_OFFLINE=1`, and reuse `speech_edit_engine`. It supersedes conflicting backend, timebase, cache and QA instructions; preserve all project-specific editorial, routing, track-layout and deliverable policies.

## 1. Inspect the edit and agree on the visual plan

- Read the active Resolve project and timeline IDs, frame rate, resolution, start and end frames, track names, enabled states, locks, and occupied spans. Note the playhead. For offline work, read the existing assembly OTIO or cut list for equivalent timing and track data.
- Use the edited WAV and SRT when available. Check that the WAV contains the actual spoken mix at the correct duration, including its multichannel routing. If needed, reconstruct dialogue from the approved timeline source trims and offsets. Use revision-matched `03_Transcripts/edited_words.json` as the preferred narration anchor source; keep edited timestamps separate from raw ASR caches. Revalidate cues if the assembly changes. Cache word timestamps in the project. If captions are missing, use existing transcript data or transcribe the edited dialogue. If using Resolve to generate captions, work on a temporary timeline copy, then return to the original. Treat captions as locators. Check difficult names, figures, and decisive word onsets against the audio or a primary source.
- Sample picture from the edit. Note the presenter’s framing and the negative space available for overlays. Read the narration through before spotting. Use typography for shifts in the argument, maps for geography, diagrams for relationships, and real images for material the viewer needs to examine.
- Present a cue table with the timeline in and exclusive out, exact spoken trigger or word onset, on-screen copy, visual action, source asset, compositing treatment, reading hold, exit, and proposed component or motion reference. Choose longer sequences where the narration supports several visual beats. Use shorter cues for names, dates, or definitions, and leave room for on-camera delivery. For a planning request, stop at the proposed plan.

### Choose the compositing treatment for each cue

- **Transparent on-camera graphic.** Keep the presenter visible. Place lower thirds, kinetic keywords, numerical callouts, arrows, and charts in clear space within the shot. Review over the actual grade and framing, keep faces and hands clear, and leave space for subtitles. Keep the exported canvas at the timeline dimensions with alpha around the graphic.
- **Opaque full-frame sequence.** Use edge-to-edge designed compositions for archival scans, maps, photographs, or a major typography beat. For narrow originals, design the field around the source or use a deliberate crop. Return to the interview on a spoken beat.
- **Two-part handoff.** Start a title or diagram over the presenter, then carry the same type or motion into the full-frame source.
- Skip small rectangular picture-in-picture image inserts unless explicitly requested. The restriction still allows transparent titles, animated diagrams, and other on-camera elements.

### Kinetic typography and animation menu

Use the current [Remocn registry](https://remocn.dev/llms-components.txt) and check each component reference. Pick motions to match the narration and adapt the layout, colors, pacing, and component defaults to the actual footage.

| Spoken beat | Treatment | Remocn references |
|---|---|---|
| A short phrase builds with the voice | Move each new word into the phrase. Time starts from the word cache. | [Kinetic Center Build](https://remocn.dev/docs/typography/kinetic-center-build), [Baton Word](https://remocn.dev/docs/transitions/baton-word) |
| One term changes or a claim is corrected | Hold the sentence while a term swaps, morph between phrases, or cross out the old claim on the correction. | [Width Lock](https://remocn.dev/docs/typography/width-lock), [Kinetic Morph Text](https://remocn.dev/docs/typography/kinetic-morph-text), [Strikethrough Replace](https://remocn.dev/docs/typography/strikethrough-replace) |
| A chapter title or emphatic word lands | Stretch short display words into place, trace letter outlines, or reveal oversized lines. Use mesh distortion selectively for a beat that calls for it. | [Stretch In](https://remocn.dev/docs/typography/stretch-in), [Outline Trace](https://remocn.dev/docs/typography/outline-trace), [Poster Crop](https://remocn.dev/docs/typography/poster-crop), [Kinetic Warp](https://remocn.dev/docs/typography/kinetic-warp) |
| A source, number, or quote needs emphasis | Have type reveal the image, roll a figure to its stated value, or bring in the attribution after the quote. | [Photo Fill Type](https://remocn.dev/docs/typography/photo-fill-type), [Slot Machine Roll](https://remocn.dev/docs/typography/slot-machine-roll), [Said Who](https://remocn.dev/docs/typography/said-who) |
| The viewer needs to find a detail or follow a relationship | Draw arrows, animate a highlight, or reveal a custom route or branching diagram in narrated order. Use chart components for sourced data. | [Ink Arrow](https://remocn.dev/docs/effects/ink-arrow), [Marker Highlight](https://remocn.dev/docs/typography/marker-highlight), [Animated Line Chart](https://remocn.dev/docs/ui-blocks/animated-line-chart) |
| Archival material moves across a sequence | Separate verified image layers for parallax, turn between manuscript pages, or turn titles into book spines. | [Parallax Depth](https://remocn.dev/docs/camera/parallax-depth), [Page Turn](https://remocn.dev/docs/transitions/page-turn), [Spine Turn](https://remocn.dev/docs/typography/spine-turn) |

For example, build “the route changed” beside the speaker, carry the word into a full-frame map, hold the old route briefly, then draw the new route as the locations are named. Give each move a spoken trigger and allow reading time after the motion settles.

When a cue needs a reference, consult the [Remotion Prompt Showcase index](Remotion_Prompt_Showcase_Reference.md#pick-references-for-the-cue). Select examples by the narration beat, available assets, and compositing treatment. Open the shortlisted original prompt, then adapt its motion to the current edit. The index includes the full Showcase and reusable editorial prompts.

### Select and adapt components

Start with what the cue should help the viewer notice or understand. Choose the motion behavior and compositing treatment, then look for a component that fits. Use the [local Motion Graphics Library](../../../Motion%20Graphics%20Library/README.md) to discover source and catalog details. RemotionUI and Remocn are starting points for expressive type, Onda for recurring lower thirds and reveals, and Opus for layered scenes or a broad search. Build custom motion when the source image, data, geography, or argument needs its own choreography.

Set a shared type hierarchy, palette, motion pace, easing, and stagger for the project. Derive them from the approved look and the energy of the edited narration. Apply the same system to third-party and custom cues. Keep recurring graphics consistent and reserve larger motion for the emphasis the voice gives it.

## 2. Prepare a fresh project and source assets

> **Start from the canonical template (`remocn-studio-template\init_studio.py`)** in `F:\GitHub\Motion Graphics Library\remocn-studio-template\` and follow [PIPELINE.md](PIPELINE.md) Stage 3–4 (`bind-cues`, `inspect-gfx-gaps` presentation-driven appraisal with no hardcoded max-gap cap, `render_pipeline.mjs --mode verify` 50%/85% dual-frame QA, `place-gfx`, and `audit-resolve`).

Use `<project>/05_GFX_Audio/motion_graphics/studio/` in the numbered layout, or `<part>/motion_graphics/studio/` in an established per-part layout. Keep the source project, dependencies, credited images, review files, and exports in the project folder. Place editable media references and final exports at their durable paths before import. Keep temporary scripts, manifests, intermediate media, and contact sheets inside the project. Use `<part>/motion_graphics/.work/` or `<project>/05_GFX_Audio/motion_graphics/.work/` for scratch work.

```text
studio/
  src/videos/<slug>/      Scene source and timed compositions
  sources/               Original scans, source metadata, and credits
  public/archive/        Local production crops and stills
  public/reference/      Edited picture and narration for review
  out/review/            Review frames and contact sheets
  out/resolve/           Verified, individually named graphics exports
  README.md              Source credits, composition IDs, and preview instructions
```

- Use real archival scans, photographs, maps, or video frames where the narration refers to a specific object, place, or event. Check that the file is large enough for the proposed move. Record creator, title, collection or shelfmark, source URL, reuse terms, and edits such as crops.
- Label a representative example by its own identity. Mark hypothetical maps, imagined architecture, and other interpretations on screen for the duration of the relevant scene. Draw simple schematics and match-cut shapes in code when their geometry needs to animate precisely.
- Start a fresh Remotion project unless the creator requests an existing studio. Use the Remotion and Remocn skills for setup and design. Check the current registry and component reference before installation, then type-check the installed source. Match the actual timeline frame rate and canvas. Distinguish the registry’s 30 fps timing units from the timeline’s frame units. Copy only the selected component source, required helpers, fonts, and media into the production project. Record component IDs, upstream sources, and license notices. Check the target studio’s installed Remotion version before adding dependencies. Match official Remotion packages to that version and verify component imports and runtime behavior in the target studio.

## 3. Author and review the graphics

Build two compositions with the same frame rate, dimensions, and total duration:

- **Full-cut preview** combines the edited picture and narration with the graphics. Prefer an existing clean reference export. A lightweight picture proxy built from the verified cut list and edited audio is suitable for review. Record any proxy differences in resolution, color, framing, or mix.
- **Graphics only** uses the same cue positions on a transparent canvas. Add isolated preview compositions for longer scenes when useful.

Keep one cue per editable sequence. Generate render and placement timing from the canonical cue record and [remap word anchors after narration changes](OTIO_Shared_Speech_Editing_Engine.md#delivery-workflow). Reuse a render when only its timeline position changed. Store the cue table details in the editable manifest alongside the cue ID, name, start offset, duration, timed sub-beats, asset credits, component source or custom implementation reference, and output filename. Use zero-based offsets and an exclusive end frame. Compute `end = start + duration`. Keep narration-driven design and transitions within the cue’s interval so adjacent shots in the edit keep their timing.

### Pilot the hardest representative cue

Choose the cue with the most demanding timing, compositing, or motion. Preview it at the actual timeline dimensions against the approved graded picture and edited audio. Check the word onsets, movement, settled reading hold, exit, subtitle and face clearance, and contrast. Render a pilot in the intended export format and verify its alpha or opaque coverage and exact frame count. Fix any issues before repeating the treatment across the remaining cues. If only a proxy is available, record its limitations and check the same cue on the graded timeline during conform.

Use frame-driven animation for camera moves, image reveals, traces, and typography. Give important text time to settle. Use readable source credits and transitions that follow the narration or the underlying picture. Remocn can supply a text reveal while the map, archival sequence, or diagram uses custom animation.

- **Zero-spoiler progressive sub-beats:** Never show a figure, percentage breakdown, attribution, or second image on frame `0` before the speaker says it. Anchor every sub-beat to its own local `beatFrame = wordFrame - cueStart` via `<Sequence from={beatFrame} layout="none">`, and replace stock single-figure components with a custom beat-driven SVG in the same style whenever multiple spoken figures must reveal sequentially.
- **Container sizing for partial overlays:** Full-canvas `@remocn` components render `<AbsoluteFill>` at composition dimensions and clip or collapse inside small side-panel cards (including inside `PaperWobble`'s `display: inline-block`). For partial overlays, use layout-native primitives (`PaperWobble` with `display: "block"; width: "100%"`, `Handwrite`, `InkUnderline`, `HandCount`, `CrumpleToss` with explicit `width`/`height`) or mount full-canvas components in a scaled viewport wrapper.
- **Coordinate-targeted annotations:** Measure `ScribbleCircle`, `InkArrow`, or lens coordinates against the framed still first—never guess blind—and verify on a still after the stroke finishes. Over busy or warm archival paintings, use high-contrast luminous ink + dark `drop-shadow` (and an optional radial spotlight dim clipped strictly to the image bounds).

Type-check and list the compositions. Open Remotion Studio for a full-cut review. Render multi-beat review stills (`reviewFrames[]`) from every cue—including *before* the first data reveal, each settled spoken sub-beat, transitions, and post-draw annotations. Inspect a contact sheet, check text at working resolution, and test each overlay type against the underlying picture. Check transparent frames both outside a cue and around any partial-frame overlay. Fix wrapping, cropping, contrast, or timing issues before the final graphics export.

## 4. Export one video-only ProRes file per cue

Render at timeline dimensions and frame rate. For transparent cues, export ProRes 4444 with PNG frames and an alpha-capable pixel format. For fully opaque cues, export ProRes 422 unless another format is requested. For Remotion’s inclusive CLI frame range, pass `start-(start + duration - 1)`.

```powershell
npx remotion render "<graphics-composition-id>" "<file.mov>" --frames=184-349 --codec=prores --prores-profile=4444 --pixel-format=yuva444p10le --image-format=png
```

The example exports 166 frames starting at frame 184. Verify every file with `ffprobe` for one video stream, zero audio streams, the intended codec/profile, resolution, frame rate, and exact frame count. Check that transparency decodes correctly on alpha cues and that opaque cues fill the frame. Keep the cue filename stable once Resolve links to it. For revised media on Windows, remove the existing clip from the timeline and Media Pool before overwriting the `.mov` (Resolve holds an OS file lock that causes `EPERM` on rename), or export a versioned file (`_v2.mov`), call `ReplaceClip`, and recheck its boundaries.

## 5. Place and verify the clips in Resolve

When the creator requests insertion, confirm the active timeline ID still matches the approved edit. Export an in-project .drt recovery copy before changing the approved timeline. Import directly into the shared graphics Media Pool bin or the established part-specific graphics bin. Use the first clear, enabled, unlocked video track above picture and adjustment or grade layers, with the intended stacking relative to any existing graphics or B-roll. Inspect tracks by content; track numbers vary. Resolve any overlap before appending.

1. Import a pilot cue using its absolute file path. Check that the clip is online and has the correct duration. Verify **Straight** alpha for transparent PNG-based exports and verify input color interpretation against the rendered sample. Use a separate pilot for each compositing treatment used.
2. Insert it as video only at `recordFrame = timelineStartFrame + cueStartOffset`. Use the full source clip. With the Resolve scripting API, specify the Media Pool item, record frame, destination track index, and `mediaType: 1`.
3. Read back the item’s start and exclusive end. Inspect a rendered timeline frame to confirm the picture and compositing. If the placement differs from the approved cue, remove the newly inserted item and correct the mapping before proceeding.
4. Insert the remaining clips. On retries, identify an existing cue by its source path and exact frame range before inserting again. Keep the underlying picture, grade, audio, and markers as the edit’s reference throughout.
5. Verify all cue ranges, their enabled track, source paths, online status, and alpha mode. Check at least one full-frame insert, one transparent overlay if present, and the transition back to picture. Restore the playhead and Media Pool folder if the insertion moved them, then save the project.

When delivering offline, include the cue sheet and the verified media, with record frames relative to the timeline start. If the project later moves, verify the destination media, relink the same Media Pool items, and check their timing and online status before removing the original copy.

In the handoff, give the project path, preview link when running, graphics track, clip count, and any unresolved asset or timing choice. A finished full-video export is a separate deliverable. If the creator wants Remotion to render it, confirm which picture and mix to use and the destination. A review proxy carries its picture and audio limitations into a full-video render.

## References

- [Remotion transparent video rendering](https://www.remotion.dev/docs/transparent-videos)
- [Remotion render CLI](https://www.remotion.dev/docs/cli/render)
- [Remocn component registry](https://remocn.dev/llms-components.txt)
