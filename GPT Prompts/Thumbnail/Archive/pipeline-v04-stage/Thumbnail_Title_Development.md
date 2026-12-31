# Studio Feureau title development

Read [shared packaging](../SEO/YouTube_Packaging_Common.md) and [long-form titles](../SEO/SEO_yt_Long.md) for source fidelity, discovery intent and copy. Use this channel's pool, weights and output scope for this workflow. Read _Channel/preferences.json and [the audience brief](Thumbnail_Creative_Brief.md).

For a new standard three-title set, develop 15–20 distinct, supported candidates privately. Explore mistaken assumptions, emotional contradictions, concrete consequences, disputed evidence, a character's decision and a changed relationship. Compare at least one scene-based angle to an interpretation of that scene. Reject unsupported claims before scoring. Preserve conjecture and avoid unverifiable quotations. Do not recycle a rejected premise with different wording.

Prefer one natural sentence of about 45–65 characters. Front-load a character or compelling event. Preserve Blitzø and other names. Avoid colons, em dashes, repeated openings, unneeded show labels and empty mystery. Read aloud. Ask why a fan would click even after seeing the episode. These are preferences. Preserve approved wording exactly.

Record the pool in a separate JSON file under Notes. Use this shape with 15–20 candidate objects, unique IDs and three selected IDs. Only selected entries require question, visual and difference. Scores are editorial points up to the maxima shown here. Never describe them as analytics, predictions or vidIQ scores.

~~~json
{
  "audience":{"belief":"…","challenge":"…","character":"…","stakes":"…","curiosity":"…","payoff":"…"},
  "candidates":[
    {"id":"T1","title":"…","evidence":"essay timestamp and support","payoff":"answer and timestamp",
     "scores":{"curiosity":25,"emotion":20,"audience":15,"specificity":15,"clarity":10,"originality":10,"visual":5},
     "question":"What is unresolved?","visual":"What evidence does the image add?",
     "difference":"How does this differ from earlier packages?"}
  ],
  "selected":["T1","T2","T3"]
}
~~~

Run python -B $runner concepts $p "$p/Notes/pool.json". Review nearest matches and revise collisions. Pick three complementary promises even if another similar angle scored higher. Keep only shortlisted copy in the response unless requested. Save the approved titles and matching design IDs in Design/brief.json before production. The concepts command never changes selections. Skip the standard pool for locked titles, limited revisions or custom counts. For discussion without a project work in chat.
