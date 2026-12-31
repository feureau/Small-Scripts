---
name: youtube-thumbnail-director
description: >-
  Directs, generates, and visually inspects YouTube long-form and Shorts
  thumbnails and portrait alpha cutouts aligned with packaging briefs. Use when
  discussing, designing, cutting out portraits for, or generating thumbnails.
---

# YouTube Thumbnail Director

Read [shared packaging](../../../SEO/YouTube_Packaging_Common.md) first, then the applicable section of [Thumbnail Director](../../../Thumbnail/Pipeline/Thumbnail_Director.md) and [visual direction](../../../Thumbnail/Pipeline/Thumbnail_Visual_Direction.md). For explicit Studio Feureau frame-based long-form work use the [frame pipeline](../../../Thumbnail/Pipeline/Thumbnail_Pipeline.md) and its export profile instead. Archived prompts are historical only.

## Hard Rules
1. **Respect Mode:** If the user asks to *discuss first*, output concept comparisons and stop without calling image generation tools.
2. **Sync With Packaging Brief:** Pair concepts directly with Title 1 / candidate titles in `<base>-youtube-packaging.md` (`1920x1080` JPG masters for long-form).
3. **Clean Portrait Alpha Cutouts:** When cutting out a subject from a photo for thumbnails, use a 2D background color model + neutral-clothing protection + largest-component mask so hair, sleeves, and jeans are never eaten; inspect the cutout composited over a contrasting background via `read_file` before building thumbnails.
4. **Mandatory Small-Display QA:** Inspect every generated thumbnail via `read_file` at full resolution and verify mobile readability (`320x180` / `160x90` landscape or `180x320` / `90x160` portrait), facial likeness, focal hierarchy, and absence of obscured UI corners.
