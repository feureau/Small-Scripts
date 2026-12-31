---
name: thumbnail-pipeline
description: >-
  Plan, produce, review and revise YouTube titles and thumbnails, including Studio Feureau frame-based long-form tests, original creative artwork, portrait alpha cutouts and Shorts cover batches. Use for next-video links in a thumbnail workflow, Studio test reports, title shortlists, concepts, artwork, revisions and local exports. Skip unrelated downloads and general SEO.
---

# Thumbnail Pipeline v0.5

Resolve links from the real skill directory in F:\GitHub\Small-Scripts\GPT Prompts\skills\Thumbnail\thumbnail-pipeline. Read [shared packaging](../../../SEO/YouTube_Packaging_Common.md) first. Use the live guides under Thumbnail\Pipeline. If moved, locate them alongside the runner, excluding Archive. Load only relevant modules. Do not recursively reload this skill through governing links.

## Select the action before producing assets

Honor explicit workflow, count, format, approved choices and session context. Identify the exact video or cut. A new URL or “next” in a Studio Feureau long-form production sequence continues frame-based work. With a lone test report outside that sequence, review results unless a retest or production is requested. A link by itself outside an established task does not authorize production.

1. **Review** — inspect the actual sources, existing packages or supplied results. Give findings and concrete recommendations only. Preserve exact verdicts and unknown shares. A numerical leader is insufficient to declare a winner. Avoid writes for read-only reviews.
2. **Title development** — for titles only, exploration, scoring or retest proposals use [title development](../../../SEO/YouTube_Title_Development.md), [strategy](../../../SEO/YouTube_Channel_Strategy.md), [evaluation](../../../SEO/YouTube_Title_Evaluation.md) and the appropriate [long](../../../SEO/SEO_yt_Long.md) or [Short](../../../SEO/SEO_yt_Short.md) prompt. Prefer one natural sentence. Return only the requested scope. For concepts add the proposed visual pairing and stop. Skip new pools for approved titles.
3. **Revision** — find the existing brief by URL or ID and preserve its production mode, paths, approved titles, concept IDs and untouched variants. Apply the relevant workflow below only to the requested changes. Retain QA history and revision counts. Recheck all affected outputs after shared changes.
4. **Shorts** — use [Shorts](../../../Thumbnail/Pipeline/Thumbnail_Director.md#shorts) for vertical cover work, including generated covers. Inspect displayed dimensions, rotation and cut identity. Follow batch discovery, deduplication, progress and resume rules. Default to one 1080 × 1920 JPG per selected unique cut. Check full size, 180 × 320, 90 × 160, preview crops and overlays. Never insert a cover into the video.
5. **Creative** — use [general long-form artwork](../../../Thumbnail/Pipeline/Thumbnail_Director.md#long-videos) for explicit original artwork, illustration and general creative requests. Default to 1920 × 1080 JPG masters for long videos. Follow the shared generation, rights, reference, revision and export rules. For a portrait cutout alone return the requested transparent asset. Preserve hair, sleeves and neutral clothing. When using a mask, check background variation and connected components. Inspect edges against contrasting backgrounds before compositing.
6. **Frame-based** — default for Studio Feureau long-form packages, URL follow-ups and Studio report replacements. Follow the procedure below. Never generate artwork in this mode. Missing frames do not authorize a switch to creative mode.

For all production use [visual direction](../../../Thumbnail/Pipeline/Thumbnail_Visual_Direction.md). Preserve the packaging brief and title-to-asset mapping. For long-form check full size, 320 × 180 and 160 × 90 with plausible UI overlays. Inspect actual outputs before approval. State gaps, substitutions or failed checks. Continue authorized production through local delivery without another routine confirmation. Never upload, start a test or change live metadata through this skill.

## Frame-based production

~~~powershell
$env:PYTHONUTF8 = '1'
$base = 'F:\GitHub\Small-Scripts\GPT Prompts\Thumbnail\Pipeline'
$runner = Join-Path $base 'thumbnail_pipeline.py'
Get-Content "$base\Thumbnail_Guided_Run.md" -Raw
Get-Content "$base\Thumbnail_Pipeline.md" -Raw
python -B $runner --help
~~~

1. Read both guides and their relevant modules. Find existing work by exact video ID in F:\Scratch\thumbnails. Read its brief and notes. Initialize new work once and set $p to the actual project path. Use channel preferences and history. Save references unchanged. Import supplied reports and explicit rejections during production.
2. Use captions first, then authorized transcription if needed. Check the opening and payoff against timestamps. Apply [the title adapter](../../../Thumbnail/Pipeline/Thumbnail_Title_Development.md) before scouting. Standard production makes three distinct packages. Use six for explicit creative exploration. Hold the constant variable fixed in a single-variable test.
3. Rebuild references from genuine frames, preserving the visual relationship. Scout E:\Movies\Hellaverse\Helluva Boss when relevant. Use the sequential PowerShell backend and resume interrupted frame jobs. Keep essay and episode times separate.
4. Maintain Design/brief.json and editable layouts. Use Thumbnail_Example.json for guided layouts. Protect faces, gestures and props on grids. Preview before applying and preserve custom HTML. Render drafts, inspect at all required sizes with badge, fix defects, re-render and inspect before recording QA. Leave uninspected drafts unapproved.
5. Use publish only for reviewed local exports. Check one crop.py -b red border and title-named 3840 × 2160 JPGs in Final Thumbnails. Update notes, README and ranking. Run python -B $runner validate $p then python -B $runner pairs $p. For a package test show **Recommended A/B/C test**, each exact title directly above its inline image, reserves afterward and a folder link. Match narrower delivery requests.
