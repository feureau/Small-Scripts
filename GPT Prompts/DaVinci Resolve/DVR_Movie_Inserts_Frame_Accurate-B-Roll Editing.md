Populate my DaVinci Resolve project/timeline with frame-accurate checkerboard B-roll (`V1`/`V2` <-> `A1`/`A2`) from `03_Transcripts/<stem>_broll_plan.json` (or `@[path/to/spotting_sheet.md]`) by executing the canonical Resolve automation prompt:

- **`DaVinci Resolve/DVR_Timeline_Assembly_From_Plan.md` — Mode 1 (Full `100%` Checkerboard B-Roll)**

Ensure the run enforces all Mode 1 invariants from `DVR_Timeline_Assembly_From_Plan.md`:
1. `.drt` template import (`1. Assembly 24p HDR.drt`, NEVER `CreateEmptyTimeline`), project-name rename (`"Assembly"` -> `project.GetName()`), backup timeline on refreshes, and post-activation Deliver `TargetDir` verification (`<proj_dir>\06_Renders`).
2. Batched media import (`<= 5–6` files), dynamic `embedded_audio_channels` inspection via `GetAudioMapping()` (`0` commentary/dub spill onto `A3–A8`), and verified project Camera MKV routing on A5 and optional A6.
3. Preserve `V5`/`A5`/`A6` edits, template adjustments, and `Blue` markers. Preserve the imported `1. Assembly 24p HDR` track and Fairlight mixer settings on both `-top` and `-bot`. Keep source-channel mapping separate from destination track formats. Activate both timelines in turn to verify their saved track states, panners, and bus routing against the imported reference.
4. Identical checkerboard B-roll on both timelines (`V1/A1` Odd, `V2/A2` Even) at `100%` speed across `0..total_edited_frames` (`gaps == []`, `overlaps == []`), explicit `SetClipsLinked(..., True)`, `10s` MCP batch limits, and `SaveProject() == True`.
