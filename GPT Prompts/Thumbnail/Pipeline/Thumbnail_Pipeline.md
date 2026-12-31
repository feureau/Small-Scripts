# Frame-based YouTube thumbnail pipeline

Version 0.5 · Long-form videos · Local production guide and command-line tools

Start here for a new video. The operator reads the essay, chooses angles, designs the image and judges the result. The runner prepares assets, renders and records the approved pairs locally. No upload, YouTube experiment or image generation occurs.

## Start with the guided run

Read [the short operator checklist](Thumbnail_Guided_Run.md) first. Use [the JSON example](Thumbnail_Example.json) for structured layout work. Run one stage at a time. Prefer a genuine two-shot when it already communicates the story. For custom designs keep the manual HTML route. The runner needs thumbnail_layouts.py alongside it. Run python -B -m unittest discover -p "test_thumbnail*.py" after changes.

## Workflow modules

1. Read [channel memory](Thumbnail_Channel_Memory.md) and [experiment review](Thumbnail_Experiment_Review.md). Check prior results and rejected ideas.
2. Complete the [audience brief](Thumbnail_Creative_Brief.md) and [title development](Thumbnail_Title_Development.md) before selecting frames.
3. Apply [visual direction](Thumbnail_Visual_Direction.md) and [technical QA](Thumbnail_Technical_QA.md) for production. Keep explicit choices and scope.

## Working agreement

- For a discussion, stop after the proposed pairs. For a production request, continue through visual review, revision, local export and documentation. Honor a requested count, exact wording, specific art direction or single-file correction.
- Use the shared [packaging guide](../../SEO/YouTube_Packaging_Common.md) and [long-form direction](Thumbnail_Visual_Direction.md) for editorial decisions. This workflow uses the creator’s established 3840 × 2160 bordered delivery format. Keep the HTML canvas at 1920 × 1080. Exporting at twice the scale does not add detail to an episode frame.
- Use genuine footage, supplied photos, licensed images, type and drawn graphics. Generated reference artwork may inform framing and color. Exclude its pixels from the new composition. Never invent expressions, evidence, dialogue or a scene. Identify composites in the log.
- Use one project per video under F:\Scratch\thumbnails. Only title-named JPGs go into Final Thumbnails. Use the README for title pairs. Do not create separate delivery folders for subsequent tests.

## Setup

Use PowerShell in this directory with Python 3.10+, Pillow, Playwright, Chrome, OpenCV, FFmpeg, yt-dlp, Impact and the creator’s crop.py. Its default location is F:\GitHub\Small-Scripts\Programming\crop.py. The render command accepts --crop for alternate locations. Run only trusted local HTML.

~~~powershell
$runner = Join-Path $PWD 'thumbnail_pipeline.py'
python $runner --help
python $runner init 'Exact video title' --url 'https://youtu.be/VIDEO_ID'
$p = 'F:\Scratch\thumbnails\Exact video title'
python $runner captions $p
~~~

Replace examples with real values. Use the exact published title in the brief, including punctuation and ø. The folder drops illegal Windows characters. Reuse the printed path. Init refuses existing directories. For a collision use a distinct folder title with the video ID, then correct the display title in Design/brief.json. Do not initialize over legacy projects. Their existing renderers still work independently.

## 1. Establish what the essay actually says

Captions tries supplied English subtitles, then automatic English subtitles. It stores the selected VTT, converts to SRT and groups cues in Source/script.txt. Inspect the first and last cues, gaps, names, negations and repeated rolling captions. Compare against the runtime. A silent outro may explain a gap. Report incomplete coverage.

If captions are absent, transcribe authorized audio with the existing [transcription utility](../../../Programming/transcribe.py) and import its SRT with `python $runner captions $p --srt 'path\to\transcript.srt'`. Check `python ../../../Programming/transcribe.py -h` for the current options. A network or access error does not establish absence. Preserve the existing transcript before a retry. Caption-only requests do not need a video download.

Read the entire transcript. Write down the opening question, strongest reversal, ending, evidence timestamps, and anything speculative. Separate essay timestamps from episode timecodes. Inspect previous thumbnails if supplied and accessible. Record every supplied title, watch time share, published choice and the exact verdict in previous_test. Distinguish a numerical leader from a declared winner. A combined title and thumbnail test cannot isolate title effects or establish absolute performance.

## 2. Choose the test

Choose distinct reasons to click, each supported by the essay. Consider a character choice, visual clue, emotional contradiction, disputed interpretation or changed relationship. Avoid three rewordings of one question. Use a question for hypothetical outcomes. Do not present paraphrases as direct quotes. Title and artwork should each add information.

- Default to three distinct packages with one visual per title. Only for an explicit open creative exploration use [expressive typography](Thumbnail_Visual_Direction.md#method-a) and [cinematic storytelling](Thumbnail_Visual_Direction.md#method-b) for each, in separate creative passes. Review six candidates before choosing three.
- For three new pairs plus a previous leader, make four. Preserve the prior title exactly for the fourth with new art. A recreation is a new candidate. Reuse the original published package as a control only when appropriate to the request.
- For thumbnail-only tests fix the title across variants. For package tests explain that both variables change. Set ranked_ids in Design/brief.json to the ordered shortlist, for example ["A", "D", "C"]. Use at most three distinct existing IDs. Remaining designs become reserves in brief order. Keep recommendation for the rationale. An empty or missing ranking shows unranked pairs without inferring a winner. Never label recommended designs as tested winners.

## 3. Find and extract strong expressions

Prefer original episode media over a split-screen essay. Search the local episode subtitles and stills first. For Helluva Boss start under E:\Movies\Hellaverse\Helluva Boss. Use FFprobe to check frame shape and rotation. The sheet preview assumes landscape 16:9. Inspect actual frames before using unusual aspect ratios. Choose a new tag per scouting range.

~~~powershell
$v = 'E:\Movies\Hellaverse\Helluva Boss\Helluva Boss S03\Helluva Boss S03E07 - YES-NO.mp4'
python $runner scout $p $v fight 1180 1276 2
python $runner extract $p $v E07 1192 1236
~~~

Scout takes start, exclusive end and interval in seconds, up to 240 frames per sheet. Inspect Review/Scouting, narrow to subsecond steps where necessary, then extract PNGs. The example writes Design/E07-1192.000.png and Design/E07-1236.000.png. Notes/frames.jsonl records source paths and requested seconds. Seeking can land near the requested time. Avoid blinks, motion blur, fades, overlays and broken packets. For external images record source URL, creator, licensing basis and local filename. Never assume a search result is cleared.

## 4. Art-direct each pair

Edit Design/brief.json. Use one object per section in reading order. Keep IDs stable across rounds. An example entry follows.

~~~json
{
  "id": "A1",
  "title": "Would Barbie Wire Save Blitzø From Striker?",
  "headline": "WHOSE SIDE?",
  "hook": "Conflicting loyalties",
  "evidence": "Essay 13:24–14:15 raises a hypothetical choice.",
  "frames": "S03E07 19:52, E07-1192.000.png, single cropped shot",
  "qa": ""
}
~~~

Edit Design/layouts.html. Replace frame.png with the extracted file, set the exact headline and match section IDs to the brief. Empty headline means text-free. Duplicate or replace sections as needed. The starter layout is a starting point. Use live HTML/CSS or SVG text, gradients, masks and traced paths. Preserve natural sightlines. Choose close crops deliberately. A divider must clear eyes, lashes, mouth, chin and focal props. Adjust crops independently. Keep important information away from the duration badge. Avoid an inner red frame because crop.py supplies the outer one.

## 5. Review before local delivery

~~~powershell
python $runner render $p
~~~

Use the printed draft path. Check badge-check.jpg for duration overlap. Visible section text must match the headline field, including punctuation. For several new or revised designs in a published project, use python $runner render $p --only D E F G with your actual IDs. Do not modify draft snapshots. Each draft contains unambiguously ID-named JPGs, three contact sheets and a snapshot. Rendering checks frame loading, section IDs and canvas size, then uses Chrome at 2× scale and crop.py -b -q 95. Inspect the actual files at full size, 320 × 180 and 160 × 90. Check the headline letter by letter, subject identity, gaze, crop edges, seams, haloing, contrast, border, bottom right and whether the viewer understands the conflict without context. Check file sizes against the intended destination.

Revise failing designs and render again. For first delivery render all together after corrections. Write specific observations in each qa field only after inspection. Complete hook, evidence and frames. Never auto-fill an acceptance claim. If an image remains unresolved, state why and keep it out of delivery.

~~~powershell
$d = Join-Path $p 'Review\Draft-REPLACE-WITH-PRINTED-ID'
python $runner publish $p $d --note 'Describe the approved creative choices and corrections'
~~~

Publish means local files only. It creates README.md, updates Notes/Production.md, records Notes/published.json, refreshes the three Review sheets and puts the JPGs together in Final Thumbnails. Windows punctuation is stripped from filenames only. Duplicate titles get ID suffixes. Keep uploaded titles exactly as shown in the README. The README and review sheets are generated files. Put hand-written notes in Notes instead. Do not hand-rename managed exports.

## 6. Revise and learn

For one existing design keep its ID, change its layout, run `python $runner render $p --only A1`, inspect it, update qa and publish that specific new draft. The other final JPGs remain untouched. Use a full render after renaming or adding titles or changing shared styles. Old exports and records are backed up in Archive under the draft ID. Keep copies of important editable source assets before changing them. Drafts are review records, not a full source backup.

Verify that every title opens its intended JPG, the comparison reflects the last revision and there are no stray outputs. Lead the chat response with **Recommended A/B/C test**. Show each ranked ID and complete YouTube title directly above its own inline thumbnail, in medal order. Follow with **Reserve candidates** in the same title-over-image format. Preserve spelling, punctuation and ø from the brief. Use each verified full JPG path. A table, contact sheet or filename alone cannot replace these pairs. Show each candidate once. Finish with a short rationale and folder link. Run python $runner pairs $p after publication to get chat-ready Markdown without re-rendering. For legacy projects without ranked_ids, order pairs manually or add the ranking before presenting. Mention significant limitations and any assumptions. No upload without a separate instruction.

After each run append findings to Notes/Production.md. Record later test dates, actual title and file pairs, shares, verdict, and what to try next. Update [pipeline history](Thumbnail_Pipeline_Changes.md) for repeatable improvements. Keep subjective performance hypotheses separate from measured outcomes.
