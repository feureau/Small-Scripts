# Experiment review

Save original references unchanged. Give each new report a separate file under Source/Reference. Preserve dates, exact verdict, test mode, public option, reference filenames or URLs, titles, durations and shares when supplied. Use the following normalized shape. Include every option.

~~~json
{"video_url":"https://youtu.be/VIDEO_ID_11","report_mode":"Title and thumbnail","verdict":"Not enough impressions to declare a winner","variants":[{"option":1,"title":"Exact title","visible_to_all_viewers":true,"watch_time_share_percent":null}]}
~~~

Run python -B $runner report $p "$p/Source/Reference/Studio-report.json". Summarize the results in previous_test and append the observed outcome and next hypothesis to Notes/Production.md. A dash means unknown. Preserve a declared winner, preferred option, all performed well, inconclusive or insufficient impressions exactly as reported. No supplied report and untested drafts are separate states outside the results ledger. Combined experiments cannot isolate title or thumbnail effects. Never infer a winner from public selection or share alone.

For similar tests compare audience intent, character, promise and image. Record what changed, what remains uncertain and a follow-up that could distinguish competing explanations. Use a fixed image to isolate title effects. Do not upload or launch tests.
