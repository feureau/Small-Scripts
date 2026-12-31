> **Before execution, read the [shared frame-rate contract](../EDLFCPX/OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

# DUAL-FORMAT (`16:9` HORIZONTAL + `9:16` VERTICAL) SMART HYBRID FORMATTER

> **Governing Skill:** [davinci-resolve-assembly](../skills/EDLFCPX/davinci-resolve-assembly/SKILL.md) — use `-top` / `-vertbot` (or `-bot`) preset naming for `vid.py` chapter-split duo renders.

You are acting as an elite Video Editor and DaVinci Resolve Automation Engineer.

Your mission is to take a finished DaVinci Resolve master timeline (`1. <Project> ...` produced by Minimal B-Roll, Full B-Roll, or `V7`/`V9` Visuals & Motion Graphics pipelines), leave the master timeline **100% untouched**, and automatically generate **two 1:1 full-mirror, ready-to-review timelines** inside the same Resolve project (`04_Timelines`):
1. **`2. <Project> - Horizontal 16x9`** (`1920x1080` or master 16:9 resolution)
2. **`3. <Project> - Vertical 9x16`** (`1080x1920` or `2160x3840`, via per-timeline custom resolution settings)

Stop cleanly after verification and `SaveProject()` — **do NOT queue Deliver render jobs**. Always run Python scripts via `DaVinci Resolve` MCP (`run_script`, or official `DaVinciResolveScript` in `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules`) with `sys.stdout.reconfigure(encoding='utf-8')`, `python -u`, and **never create or write files into an `o/` subfolder**.

---

### SMART HYBRID LAYOUT RULES (1:1 FULL MIRROR, DEFAULT `50/50`)

Every frame of the master timeline is classified into one of three visual states:

| Timeline State | Trigger / Condition | Horizontal (`16:9` `1920x1080`) | Vertical (`9:16` `1080x1920`) |
| :--- | :--- | :--- | :--- |
| **`SOLO_CAMERA`** | Talking-head only (no B-roll above speaker) | Full-Screen `16:9` Camera (`Zoom=1.0`, `Pan=0`, `Tilt=0`, `Crop*=0`) | Full-Screen `9:16` Camera (zoomed to fill height, speaker centered in **upper-middle safe zone** `~12%–68%` height so bottom Shorts/TikTok UI & captions never cover mouth) |
| **`SPLIT_SCREEN`** *(Default `50/50`)* | Talking-head + `[Proof Receipt]`, `[Visual Demo]`, `[Named Reference / List]`, or `[Archival Still]` | **`50/50` Side-by-Side:** Left `960x1080` = B-Roll / Re-Staged Still (`CropRight` clean centerline) \| Right `960x1080` = Camera (`CropLeft` clean centerline, speaker face centered in right half) | **`50/50` Top/Bottom:** Top `1080x960` = B-Roll / Re-Staged Still (`CropBottom` clean centerline, full `1080px` width preserves `16:9` B-roll) \| Bottom `1080x960` = Camera (`CropTop` clean centerline, face biased into upper portion of bottom half above UI bar) |
| **`FULLSCREEN_BROLL`** | `[Audio Punch-In]` or `[Cutaway Beat]` (source moment takes over) | Full-Screen `16:9` B-Roll (`Zoom=1.0`, `Pan=0`, `Crop*=0`) | Full-Screen `9:16` B-Roll (zoomed vertical fill for single-subject shots, or centered `16:9` over darkened/obsidian `#04060A` fill for wide/UI shots) |

---

### PHASE 0: NON-DESTRUCTIVE MASTER DISCOVERY

1. **Connect & Snapshot Master State (NEVER Modify `1. <Project>`)**:
   - Connect to the running Resolve project and lock reference to the source master timeline (`orig_tl = proj.GetCurrentTimeline()`), recording `fps`, `start_frame`, `tl_w`, `tl_h`, and folder bins. Do not edit `orig_tl` directly.
   - Auto-detect active tracks on `orig_tl`:
     - **Camera A-Roll track (`cam_track`):** `V5` (standard `.drt` Minimal/Assembly) or `V1` (offline `.otio` import), asserting `cam_track` is enabled (`True`).
     - **B-Roll / Visual tracks:** Primary/Secondary B-roll (`V6`/`V7` above `V5`, or `V2`/`V3` above `V1`), `V7` archival stills, **`V9` Motion Graphics**, Look/Adjustment clips (`V4`/`V8`), Fairlight audio (`A1`–`A6`), and `Blue` chapter markers.

2. **Load Cue Metadata & Trigger Tags**:
   - Inspect `<proj_dir>/03_Transcripts/*_minimal_broll_plan.json` (and/or `visual_plan.json`) for exact `[rec_in, rec_out]` bounds, `media_type` (`"video"` | `"still"`), `trigger_tag` (`[Proof Receipt]`, `[Visual Demo]`, `[Cutaway Beat]`, `[Audio Punch-In]`, `[Archival Still]`), and raw still paths (`02_Footage/Images/raw/` or `img/raw/`).
   - **Planless Fallback:** If no plan JSON exists, read live track items directly from Resolve (`GetStart()`, `GetEnd()`, `GetMediaPoolItem().GetClipProperty("Type")`) and default spoken B-roll/still intervals to `SPLIT_SCREEN` unless explicitly tagged full-screen by the user.

---

### PHASE 1: INTERVAL PARTITIONING & HYBRID `V7` / `V9` ASSET PREPARATION

1. **Partition Timeline Intervals Cleanly (No Overlap / Zero Drift)**:
   - Flatten B-roll/still intervals into sorted, non-overlapping spans across `[start_frame, max_content_end]` (checking `max(it.GetEnd())` across content tracks rather than `tl.GetEndFrame()` alone due to `V8` Adjustment Clips).
   - Map every contiguous span to `SOLO_CAMERA`, `SPLIT_SCREEN`, or `FULLSCREEN_BROLL`.

2. **Hybrid `V7` Archival Still Re-Staging (`0%` Crop)**:
   - Whenever `V7` / `[Archival Still]` originals exist in `raw/<alpha_slug>.*`, stage exact uncropped `#04060A` obsidian half-panel mattes so neither aspect ratio double-pillarboxes or leaks the speaker around margins:
     - **`02_Footage/Images/split_h/<alpha_slug>.jpg` (`960x1080`):** Uncropped longest-axis fit centered on `960x1080` `#04060A` for **Horizontal Left `50%`**.
     - **`02_Footage/Images/split_v/<alpha_slug>.jpg` (`1080x960`):** Uncropped longest-axis fit centered on `1080x960` `#04060A` for **Vertical Top `50%`**.
     - **`02_Footage/Images/full_v/<alpha_slug>.jpg` (`1080x1920`):** Uncropped longest-axis fit centered on `1080x1920` `#04060A` for any `FULLSCREEN_BROLL` vertical still.
   - Maintain **strictly digit-free alphabetic slugs** (`[a-z_]`) and visually verify re-staged contact sheets via `read_file`.

3. **Responsive `V9` Motion Graphics (`16:9` & `9:16`)**:
   - **Horizontal (`16:9`):** Keeps native `1920x1080` `motion_graphics/renders/<comp_id>.mov` overlays (`Alpha mode = "Premultiplied"`).
   - **Vertical (`9:16`):** Check `<proj_dir>/motion_graphics/studio/` (or `05_GFX_Audio/studio/`) for responsive `<hyphen-id>-Vertical` (`1080x1920`) compositions matching **`DVR_Remotion_Motion_Graphics.md`**.
     - If present: batch-render missing/outdated `.mov`s into `motion_graphics/renders_vertical/<comp_id>.mov` (`--gl=angle --image-format=png --pixel-format=yuva444p10le --codec=prores --prores-profile=4444`, skipping clips already passing `ffprobe` packet check).
     - **Resolve-Only Fallback (No Studio Found):** In Vertical `V9`, scale/reposition compatible top Tier A banners into the top safe zone (`y ~ 160px`), disable `16:9` left-third Tier B cards that clip off-screen (`SetClipEnabled(False)`), and report any disabled `V9` cards cleanly in the handoff notes.

---

### PHASE 2: DUAL TIMELINE CONSTRUCTION & TRANSFORM APPLICATION

Duplicate `orig_tl` twice via `orig_tl.DuplicateTimeline(...)` (preserving all Fairlight audio `A1`–`A6`, `V4`/`V8` look/adjustment clips, and `Blue` chapter markers 1:1; use batches of `<= 35–45` clips per MCP `AppendToTimeline` / transform loop to stay under the `10s` MCP timeout):

1. **Build `2. <Project> - Horizontal 16x9` (`1920x1080` / Master Res)**:
   - Rebuild/slice `cam_track` segments at every `SOLO_CAMERA` ↔ `SPLIT_SCREEN` ↔ `FULLSCREEN_BROLL` boundary from exact source `[src_in, src_out]` (`Events[]`) with linked `A5`/`A6` preserved cleanly (keeping `Smooth Cut` or straight cuts intact on intra-camera seams).
   - Apply exact static Transform/Crop properties per segment (no keyframes needed):
     - **`SOLO_CAMERA` Camera segment:** `ZoomX = ZoomY = 1.0`, `Pan = 0.0`, `Tilt = 0.0`, `Crop* = 0.0`.
     - **`SPLIT_SCREEN` (`50/50`) Camera segment:** `CropLeft`/`CropRight` trimmed to a crisp right-half window (`x: 960..1920`), `Pan` centered on speaker's face inside the right `960px` panel (`+480px` center offset calibrated to subject framing).
     - **`SPLIT_SCREEN` (`50/50`) B-Roll Video:** Positioned into left `960x1080` panel (`Pan` shifted left `-480px`, `CropRight` clean centerline seam).
     - **`SPLIT_SCREEN` (`50/50`) Archival Still (`split_h/`):** Positioned in left `960x1080` panel with `Scaling = resolve.SCALE_USE_PROJECT` (`2.0`), `Crop* = 0.0`, Dynamic Zoom, `10f Blur Dissolve`, and short **`SetRightOffset` still-duration trim**.
     - **`FULLSCREEN_BROLL`:** `Zoom = 1.0`, `Pan = 0.0`, `Tilt = 0.0`, `Crop* = 0.0` covering Camera cleanly.

2. **Build `3. <Project> - Vertical 9x16` (`1080x1920` Custom Timeline Settings)**:
   - Enable per-timeline custom resolution **without altering Project Master Settings**:
     ```python
     v_tl.SetSetting("useCustomSettings", "1")
     v_tl.SetSetting("timelineResolutionWidth", "1080")
     v_tl.SetSetting("timelineResolutionHeight", "1920")
     v_tl.SetSetting("timelineOutputResolutionWidth", "1080")
     v_tl.SetSetting("timelineOutputResolutionHeight", "1920")
     ```
   - Slice `cam_track` segments cleanly at every boundary matching Horizontal (`1:1` audio & markers intact) and configure properties:
     - **`SOLO_CAMERA` Camera segment:** Scale `16:9` source to fill `1920px` height (`Scaling = resolve.SCALE_FILL` / `Zoom ~ 1.78` depending on timeline mismatch rule, `Crop* = 0.0`), centering speaker's face vertically in the upper-middle safe zone (`~12%–68%` frame height) clear of bottom Shorts/TikTok/Reels overlays.
     - **`SPLIT_SCREEN` (`50/50`) B-Roll Video (Top Half `1080x960`):** Fit full `1080px` width inside the top half (`Tilt` shifted `+480px` toward top center, `CropBottom` crisp centerline seam at `y = 960`), keeping almost 100% of `16:9` composition visible.
     - **`SPLIT_SCREEN` (`50/50`) Archival Still (`split_v/`):** Placed in top `1080x960` panel with `Scaling = resolve.SCALE_USE_PROJECT`, `CropBottom` seam / top positioning, Dynamic Zoom, `10f Blur Dissolve`, and short `SetRightOffset` trim.
     - **`SPLIT_SCREEN` (`50/50`) Camera segment (Bottom Half `1080x960`):** `Tilt` shifted toward bottom panel with speaker's head/eyes framed in the upper `65%` of the bottom panel (above the bottom ~20% platform UI overlay), and `CropTop` cropped cleanly at the `y = 960` centerline seam so zero overlap bleeds into the top B-roll panel.
     - **`FULLSCREEN_BROLL`:** For single-subject shots, start from Project Settings scaling and use Transform zoom and `Pan` for subject framing. Stage wide/UI shots on a vertical matte with space in the upper-middle safe zone.
   - **Swap `V9` Motion Graphics (If Present):** Import `renders_vertical/<comp_id>.mov` into Media Pool bin **`"Motion Graphics (Vertical)"`**, set `Alpha mode = "Premultiplied"`, replace `V9` clips on `v_tl` at identical `rec_in`/`duration` spans (verifying `cur_dur == target_dur`), or apply Resolve-only fallback if no vertical studio exists.

---

### PHASE 3: COMPOSITE VISUAL QA GATE, INTEGRITY CHECK & SAVE

1. **Automated Integrity Assertions**:
   - Assert `orig_tl` (`1. <Project>`) is **100% unmodified**.
   - Assert both `2. <Project> - Horizontal 16x9` (`1920x1080`) and `3. <Project> - Vertical 9x16` (`1080x1920`) share the exact same content end frame (`max(it.GetEnd())`), identical `A1`–`A6` audio counts/sync, identical `Blue` chapter marker timestamps (`unsnapped == []`), `0` intra-track overlaps, and exact short still durations.

2. **Visual Composite QA Inspection (`ExportCurrentFrameAsStill` + `read_file`)**:
   - Export composite stills from **both** timelines covering every active visual mode (`SOLO_CAMERA`, `SPLIT_SCREEN` video, `SPLIT_SCREEN` still, `FULLSCREEN_BROLL`, and `V9` overlay if present) into `<proj_dir>/04_Timelines/qa/` (or `motion_graphics/qa/`).
   - Inspect **100% of exported QA JPGs via `read_file`**: verify sharp `50/50` center split seams (`x=960` / `y=960` with zero black slivers or bleed across the seam), zero cropped faces, clear bottom safe zone in Vertical `9:16`, uncropped `#04060A` `V7` stills, and readable `V9` overlays.

3. **Save Project & Stop Before Deliver**:
   - Call **`save_ok = resolve.GetProjectManager().SaveProject()`** and assert `save_ok == True`.
   - Do **not** queue Deliver jobs; leave `1. <Project>` (master), `2. <Project> - Horizontal 16x9`, and `3. <Project> - Vertical 9x16` ready for creator review.
