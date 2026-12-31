# Guided thumbnail production · 0.5

Use this as the operator checklist for [the pipeline](Thumbnail_Pipeline.md). Work one stage at a time. Keep evidence and decisions in the project so a different model can resume. Use the current project’s actual files and episode timestamps. The example is a pattern, never a source of facts about another video.

## 1. Build an evidence list

Read the opening, conclusion and the passages around each candidate moment. For long transcripts read in timestamped chunks and keep one sentence per chunk. For each idea write the moment, the viewer’s question, the answer the essay supports, and what would overstate it. Reject a title if you cannot point to a passage that pays it off. Check dialogue against episode subtitles before using quotation marks.

Record the original title, each reported pair and share, verdict and any supplied reference before planning. If missing, state that and proceed. Do not infer a winner from the largest number. Separate what a reference actually shows from speculation about why it worked. Save reference artwork unchanged in Source/Reference. Rebuild using real footage.

Follow the [channel memory](Thumbnail_Channel_Memory.md) and [experiment](Thumbnail_Experiment_Review.md) procedures for supplied evidence. Use the [creative brief](Thumbnail_Creative_Brief.md) and [title workflow](Thumbnail_Title_Development.md) for three fresh packages. Skip title development for approved titles. Select a [visual treatment](Thumbnail_Visual_Direction.md) per package and follow [technical QA](Thumbnail_Technical_QA.md).

## 2. Choose distinct questions before laying out pixels

Only for an explicit three-challenger plus leading-title request, use this sequence.

1. Recreate the leading idea using the exact title. Describe which face is larger, gaze, gesture, distance, text and contrast. Preserve a text-free composition when it matters. If the gesture is unavailable, choose an honest equivalent and disclose the difference.
2. Pick one specific contradiction. Example — someone willing to risk his life cannot manage a coffee date. An actual cup plus “JUST COFFEE?” adds information to the larger title.
3. Find a consequence for someone else. Example — a missed call ties the romance to a daughter. Protect both the expression and the phone.
4. Find a different interpretation of the outcome. Example — after rejection, staying for a movie demonstrates change. “HE STAYED” needs the scene that proves it.

Follow explicit counts first. For an open six-candidate batch make three distinct titles, with headline and cinematic versions of each. If two hooks have the same answer, replace one. Avoid generic “truth revealed” language and unverified claims about what everyone missed.

## 3. Choose frames visually

Complete the [visual brief](Thumbnail_Visual_Direction.md#visual-brief) for each selected ID. Keep one record in Design/brief.json or the linked packaging brief. On resume compare source, frame choices, title, method, headline, typography, crop and output shape before reusing an accepted variant. Preserve attempt counts. Track pending, revised and blocked work in Notes/Production.md without filling qa before inspection.

Scout in broad passes and narrow around the strongest moments. Compare at least two expressions when possible. Prefer a single shot with the right gesture, clean silhouettes and useful space for type. Use a split for comparisons across moments. Keep editorial composites distinguishable from literal episode events. Record the episode time separately from the essay time. Never use a face with a blink, accidental grimace or cut-off jaw just because the timestamp matches.

## 4. Optional guided layout

Use the commands below after init, captions and extract. The [worked JSON](Thumbnail_Example.json) is a fragment. Retain title, url, previous_test and recommendation in Design/brief.json. Replace all examples with evidence for this project. Keep qa blank until review.

~~~powershell
python $runner grid $p ep-1055.000.png ep-1219.000.png
python $runner compose $p
# Inspect Design/layouts.preview.html and check the intended section IDs.
python $runner compose $p --apply
python $runner render $p
~~~

- Read each Review/Grid image. Its axes run 0–100 from left to right and top to bottom. Use the original image coordinates. Mark [left, top, right, bottom] around everything that must remain visible. Include eyes, lashes, mouth, chin, gesture and any essential prop. For two people in one frame use the union. A grid is for measurement only.
- One panel fills the canvas. Two use a diagonal divider. split_at gives the left panel’s approximate width in percent, from 40 to 60. zoom starts at 1. Increase in small steps if there is room. Give the subject holding an object more width. A box spanning too much of the image will fail. Never shrink it to hide a real problem. Change frame, use a wider panel, remove type if appropriate, or manually compose.
- The optional composer fits a one-line headline and highlights accent, defaulting to the last word. Use a concise phrase of one to four words. Empty headline gives text-free art. The renderer checks the visible words against the brief. Plain HTML is still supported. Use it for exact reference matching, top headlines, traced cutouts, three subjects, custom fonts and unusual spacing. Do not run compose --apply over manual edits unless replacing them intentionally. It rebuilds every section and backs up the prior HTML in Archive.
- Exact box protection applies to this generated layout only, before export. The operator marks the boxes. No automatic facial recognition or quality prediction is involved.

## 5. Review like a second editor

Apply the [source comparison](Thumbnail_Visual_Direction.md#compare-and-revise) beside the actual frames. For headline art cover the words first, then check each glyph. For text-free art check the gesture and question without a title. Inspect full JPGs, 320.jpg, 160.jpg and badge-check.jpg. The badge is a simulated long duration on the review sheet only. At mobile size, first name the subject, visible action and emotion without reading the title. Then read the exact title. If these do not form one clear question, revise. Check every candidate separately.

| Defect | Correction |
|---|---|
| Eye or prop touches divider | Widen that panel, zoom out, switch frames or move the divider. |
| Mouth hidden by words | Change crop or place words in unused space. |
| Two faces bleed together | Use a clean cut or an intact shot. |
| Last word behind badge | Shorten headline, move it up or use two lines manually. |
| Bottom gap or duplicate border | Check canvas coverage and remove any baked-in border before crop.py. |
| Same premise as previous low-share pair | Explain what changes or choose another angle. |

Write a concrete qa observation for every ID after inspection. Record a defect and correction when there was one. If visual review is unavailable, leave drafts unapproved. Never edit snapshot.json to force publication. For a first delivery render all designs together. On an existing project, render a subset with python $runner render $p --only D E F G. Use the new draft for publication. Keep the current IDs, titles and layout of every untouched design unchanged. Use a full pass after global CSS or title changes.

## 6. Deliver and learn

Rank only designs that pass factual and visual checks. Choose complementary hypotheses over three nearly identical favorites. Preserve ranking in ranked_ids. Run pairs and show each exact title immediately above the correct JPG in chat, then reserves and the folder. Record changed assumptions and avoid claims about future performance.

For cross-model evaluation use a copy of one previous project with the same source frames and transcript, hide the old outputs and compare blind at 160 pixels. Record unsupported claims, clipping, wrong pairs, number of revision passes and human preference. Recheck on a different episode. A successful code test alone cannot establish equal creative quality.
