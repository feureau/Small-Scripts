# When a Short goes wrong

Read the tool's result first: it says what happened, what was charged or refunded, and the call
that comes next. Follow it over this table, and report charges only from results. Every call
below that names a `videoId` uses the one this conversation's result returned.

| Situation | What to do |
| --- | --- |
| A scene was refused by the video model's content rules | Tell the creator which scene, and that it was refunded when the result says so. Propose a different description of what that scene shows (the narration stays), and on a yes call `vidiq_generate_video` with `videoId`, `scene`, and that description as `prompt`. Never send "Another take" or the refused words again: the same words are refused, uncharged. A video put together without the scene gets it back by itself once it is made again. |
| "Not enough credits" before anything started | Nothing was charged. Show the result's card or link once and stop. Retry only after the creator says they added credits. A shorter script makes a shorter video; its price comes from the next result. |
| The yes to the full video is short of credits | Nothing was charged. The result offers what the credits cover now (such as the next shot or a shorter version) with its price: ask about that in one line, and after a yes call it exactly as the result says, `planId` and `expectedCredits` included. Show the result's link for more credits. |
| The creator wants one scene changed | Call `vidiq_generate_video` with `videoId`, `scene`, and `prompt` saying only what to change ("Another take" for a fresh take). It is charged as a clip; `quoteOnly: true` first gives the price when the creator asks. The video is put together again by itself. Do not re-plan the whole video. |
| The creator wants a different look, where the result said a preview started | `restyle: true` with `videoId`, and `prompt` saying what should be different, remakes the preview at its clip price; the rest follows that look. Without a preview, change one scene instead. |
| The creator wants different words after the start | Say that the shots were cut to the first voice. Offer either new narration on this video (`videoId` with `narration` in their exact words, `quoteOnly: true` first for the price) or a new video from the new script, which starts a new, charged first part. Let the creator choose. |
| Another voice | `vidiq_voiceover_list_voices`, then `videoId`, the same `narration`, and the chosen `speakerVoiceId`, with `quoteOnly: true` first for the price. |
| Captions on or off, or the voice or music taken off | `videoId` with `captions: "on"` or `"off"`, `removeNarration: true`, or `removeMusic: true`, each alone. None is charged. |
| Music under the video | `videoId` with `music` (a style in a few words, or "auto"); `quoteOnly: true` gives its price first. |
| The result says the video is "Not narrated" | Tell the creator it plays without a voice and what the result says about the narration's charge. Offer narration on the same video with `videoId` and the script as `narration`, priced first with `quoteOnly: true`. |
| The preview or video is slow | Where a card shows the video, it updates by itself: tell the creator so and do not poll. In a chat with no card, keep polling `vidiq_job_poll`; renders take minutes. Never start the same video again. A `duplicate_submission` refusal names the job to poll; `vidiq_jobs_list` recovers an interrupted one. |
| `vidiq_generate_video` is not listed, or lists no `narration` and `voiceover` fields | This connection cannot make a narrated video, and a call with those fields would be refused. Deliver the approved script, title, and description, and say a narrated video can be made where vidIQ's video tool takes them. Do not fall back to a silent video unasked. |
| The upload or post fails | Follow `vidiq-publishing` and its delivery and recovery steps; keep the finished video's link exactly as returned. |
