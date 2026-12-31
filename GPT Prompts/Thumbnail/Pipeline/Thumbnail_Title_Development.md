# Studio Feureau title development

Read [shared packaging](../../SEO/YouTube_Packaging_Common.md), [title development](../../SEO/YouTube_Title_Development.md), [channel strategy](../../SEO/YouTube_Channel_Strategy.md), [evaluation](../../SEO/YouTube_Title_Evaluation.md) and [long-form metadata](../../SEO/SEO_yt_Long.md). Apply the [audience brief](Thumbnail_Creative_Brief.md) once. SEO owns editorial defaults and scoring. This adapter owns runner serialization. Reuse approved titles or an existing compatible shortlist. Skip pool submission for locked titles, revisions, smaller sets and chat-only work. For a fresh standard project requiring a full pool, use the runner format below. Assess proposed visuals provisionally before production.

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
