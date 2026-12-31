---
name: thumbnail-pipeline
description: Plan, produce or revise Studio Feureau’s long-form YouTube thumbnail and title tests using the local frame-based pipeline. Use for a next-video URL in a thumbnail workflow, YouTube Studio test reports with replacement requests, or reviewing and exporting existing thumbnail projects. Skip unrelated video downloads and general SEO advice.
---

# Thumbnail Pipeline

Use the live checkout so future pipeline changes apply immediately. In PowerShell set these variables for each shell session.

~~~powershell
$env:PYTHONUTF8 = '1'
$base = 'F:\GitHub\Small-Scripts\GPT Prompts\Thumbnail\Pipeline'
$runner = Join-Path $base 'thumbnail_pipeline.py'
Get-Content "$base\Thumbnail_Guided_Run.md" -Raw
Get-Content "$base\Thumbnail_Pipeline.md" -Raw
python -B $runner --help
~~~

Read both guides and their 0.4 modules for the requested stage. Use the live channel preferences and history. For title work read ../../SEO/YouTube_Packaging_Common.md first, then Thumbnail_Title_Development.md and its linked SEO guides. SEO owns the editorial rubric, channel strategy and title action modes. Reuse existing selections and skip pool generation for approved titles. Develop the audience brief and title shortlist before frame scouting. Prefer one-sentence titles. Honor locked choices and explicit counts. Standard production uses three pairs, with six reserved for explicit creative exploration. Continue through production without a new approval pause when already requested. For titles only give the shortlist. Record explicit rejections and import supplied reports through the runner. Use the default sequential PowerShell backend and resume interrupted frame jobs. Run validate after publishing. Resolve their relative links from the guide directory. Use the current guide for command syntax, defaults and project structure. If the checkout moved, locate the live Pipeline guides and runner together, excluding Archive before proceeding.

1. Match scope. For planning, stop at proposed pairs. For existing work, find the project by video ID under F:\Scratch\thumbnails and read its brief and notes. Preserve untouched variants. For a new production, initialize once and set $p to the actual project path.
2. Save supplied references unchanged. Record exact titles, shares and Studio verdict. A leading share alone does not establish a winner. Use captions first, then authorized transcription if necessary. Tie each hook to a timestamp and check its payoff.
3. Follow explicit counts and locked titles. Otherwise use the guide’s defaults. Distinguish the viewer questions before designing. For a leading-title remake preserve the visual relationship and rebuild from genuine frames. Never generate artwork. Scout the local Helluva Boss library at E:\Movies\Hellaverse\Helluva Boss when relevant.
4. Use Design/brief.json and editable layouts. Follow Thumbnail_Example.json for guided layouts. Measure protected faces and gestures on grids, preview before applying, and preserve custom HTML. Render drafts and inspect each at full size, 320 and 160 pixels with the duration badge. Fix clipping, weak expressions, obstructed text and divider collisions. Re-render and inspect before recording QA. If visual inspection is unavailable, keep drafts unapproved.
5. Use the runner’s publish command only for reviewed local exports. Verify one red border via crop.py -b and title-named 3840 × 2160 JPGs in Final Thumbnails. Update project notes, README and ranking. Never upload or start a test through this workflow.
6. Run python -B $runner pairs $p. Under **Recommended A/B/C test**, put each exact title directly above its inline local image. Show reserves afterward and link the output folder. Mention any source limitations or departures from the reference.
