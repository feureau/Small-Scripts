# Three-Minute Shorts Chapter Markers

> **Governing Skill:** [video-subtitles-and-shorts-edl](../skills/SEO/video-subtitles-and-shorts-edl/SKILL.md)

Create a Resolve-compatible chapter-marker EDL for longer, self-contained Shorts from a finished video essay. This is an offline marker task. Write a separate EDL and leave the render, timeline, and existing marker files untouched.

## Identify the source and clock

- Use the exact finished render the user specifies. For a numbered project with paired HDR-top and HDR-vertbot (or HDR-bot) renders, use HDR-top by default. If there are multiple plausible main renders, ask which one to use.
- Match the English SRT by the complete render stem. Prefer the corrected `-en.srt` and use the same-stem canonical SRT if needed. Ask for a matching transcript if neither exists. Use aligned word timestamps and audio when available to locate speech more precisely.
- Probe the render for its frame rate and duration. Use zero-based render-relative timecode. Use a verified timeline offset only when the user explicitly targets a Resolve timeline. Verify that the frame rate and timecode mode can be represented and round-tripped through the intended importer. The default format below is 24 fps non-drop-frame.
- Treat older marker positions as candidate transitions. Check them against the finished render's captions or audio before adopting them.

## Choose the cuts

- Group adjacent beats around one main idea. Give each Short a spoken opening that establishes the subject for someone who did not see the previous clip. Read the first few seconds on their own. Move the boundary when the opening depends on an unexplained name, pronoun, or previous conclusion.
- Follow the opening through to a complete payoff. End on the last line that lands the point, before the next subject starts. Prefer shorter sections when the next beat would dilute the premise. If the section is too long, find an earlier complete payoff or divide it into two self-contained Shorts.
- Place cuts in a nearby pause where possible. Use reliable word timing or listen around the cut when available. Otherwise use the matching SRT and flag the boundary as caption-checked. Keep enough lead-in to avoid clipping the first spoken word.
- Cover the essay with adjacent, chronological, non-overlapping intervals, starting at frame zero. Use half-open intervals `[start, end)`. One marker starts each Short and also ends the preceding section.
- Find the actual standalone sign-off, if present. Add a final `Outro: Closing Sign-Off` marker at its start so the last content Short ends there. When the essay ends on its final point, use the verified render end as the last Short's end. Avoid adding an end marker at the render's last frame.
- Require every chapter interval to be strictly shorter than 180 seconds, including the last content Short. At 24 fps the maximum is **4,319 frames**. For other supported rates, check `duration_frames / fps < 180` using exact arithmetic. Do not use displayed rounded seconds as the duration check.

## Write the EDL

Save `<exact-render-stem>-shorts-3min.edl` beside the render, typically in `06_Renders`, unless the user supplies another destination. Use sequential three-digit events, reel `001`, track `V`, and cut type `C`. For each blue point marker, use identical source and record in/out values with the out exactly one frame after the in, and set `|D:1`.

Put the complete section range and duration in the marker text. Use `Short NN: <Title>` with a specific title. Include brief excerpts of the actual spoken opening and closing cues. Keep the metadata on one physical line and replace any embedded pipe with a slash.

The first two Doctor Doom markers below illustrate the format. The second marker closes the first section. The following marker in the full EDL starts at `00:04:42:21`.

```text
TITLE: DOCTOR DOOM BUILDUP - LONG SHORTS 24 FPS
FCM: NON-DROP FRAME

001  001      V     C        00:00:00:00 00:00:00:01 00:00:00:00 00:00:00:01
 |C:ResolveColorBlue |M:Short 01: Did Marvel Skip Doctor Doom's Buildup? (178.7s, 00:00:00:00-00:02:58:17) -- Hook: "There's been a lot of discussion about how Marvel didn't spend enough time to build up Doctor Doom..." -> Close: "Infinity War did most of the heavy lifting there." |D:1

002  001      V     C        00:02:58:17 00:02:58:18 00:02:58:17 00:02:58:18
 |C:ResolveColorBlue |M:Short 02: How the Infinity Stones Built Up Thanos (104.2s, 00:02:58:17-00:04:42:21) -- Hook: "But I don't want to undersell what Marvel accomplished with Thanos." -> Close: "filmmaking history." |D:1
```

## Validate and deliver

- Compute timecodes from integer frames. Check valid frame fields, consecutive event and Short numbers, strictly increasing starts, and one-frame point events. Check the intended ranges for gaps, overlaps, and the strict duration cap.
- Parse the saved EDL with `Programming/markerinjector.py` using its read-only parser. Verify that the imported starts reconstruct the intended intervals using consecutive markers and the actual render duration. Check that the last Short ends at the sign-off marker or render end as intended. Validate without invoking the injector's video-writing entry point.
- Deliver the EDL link and a compact cut list with Short number, title, in/out timecodes, and duration. Give the count and duration range, identify any separately marked outro, and flag boundaries checked only against captions.
