---
name: vidiq-idea-to-short
description: Make a Short worth posting when the request asks for an outcome or a story, not a clip. Watches the channel's best Shorts, takes the form of the strongest, picks a new idea with proof of demand, checks the facts with sources, writes the script at the length that form or story needs, quotes it, then makes the narrated video, finishes it on the creator's yes, and offers to post it. Use for 'make me a Short for my channel', 'what Short should I make, then make it', 'turn this idea into a YouTube Short', 'make and post a Short', a story or explainer topic with no script ('a video about the Mona Lisa theft'), or 'make a narrated Short from my script'. Not for a visual subject, a clip, b-roll, or a model or length for one take, which go to vidiq-video-generation.
---

# vidIQ Idea to Short

A Short that works is a new idea told in a form this channel's viewers already proved they watch.
Copy the form of the channel's best Shorts closely; never copy their story. Make it with
`vidiq_generate_video` and carry it to a post. If `vidiq_generate_video` is not listed, or its
listed schema has no `narration` and `voiceover` fields, deliver the script and the package, and
say that a narrated video needs a vidIQ connection whose video tool takes them.

## Only for a request that asks for an outcome or a story

Read what the request brings, and what its topic is, before anything else.

- **It brings the content or the controls** (its own shots, a picture, an exact description of a
  clip, a model, a length for one take, b-roll, a product shot), **or names a visual subject**
  (what to see: a fox running through snow, a drone shot over mountains, coffee being poured):
  this skill does not apply. Follow `vidiq-video-generation` and make what was sent, at the quoted
  price, with nothing added: no research, no rewritten shots, no voiceover it did not ask for, no
  question.
- **It brings its own script for a narrated Short**: skip steps 1 to 6 and follow
  [A script the creator wrote](#a-script-the-creator-wrote).
- **It asks for an outcome** (a Short or video for my channel, one that gets views): follow this
  skill from step 1.
- **It names a story or explainer topic** with no script (an event, a person, a piece of history,
  a mystery, a how or why question, a claim that needs facts): it is a story, and a story is never
  one clip. With a channel named, or a video asked for the creator's channel, follow this skill
  from step 1. Otherwise skip the donor steps and go to step 4's idea check only if the topic is
  open; check the facts (step 5), write a script with a hook, rising stakes, tension, a payoff and
  a reframe at the length the story needs (about 150 to 250 words, 60 to 100 seconds, unless a
  length was stated), and make it as a narrated video of several scenes (step 7).

Reuse the idea, channel, and evidence already in the conversation, including results from
the `vidiq_youtube_video_idea` tool or `vidiq-shorts-inspiration`; never rerun their
research, and with an idea already chosen skip step 4. In steps 1 to 7, each paid step is priced
first, in one line; ask no other question. Never ask for scene counts, shot or video lengths, a
model, or a resolution.

Each part of the method applies only where it helps:

| Part | Use it when | Never when |
| --- | --- | --- |
| Study the channel's best Shorts | the channel, or its niche, has Shorts that beat its typical views; a narrated story or explainer | a clip, an ad from a given brief, b-roll, a product shot |
| Bend the best Short's form | a donor was studied and its form is narration over pictures | the creator gave a script or shots; the winners are a person on camera |
| Length from the donor | no length was stated | a length was stated: keep it |
| Lines said on camera between narration | the donors have them, or the creator asks | otherwise; never under the narration |
| Demo of the first 30 seconds | the video is over 45 seconds or its quote is over 300 credits: propose it | shorter or cheaper videos |
| Storyboard and take review | several shots with recurring people or props | one clip, b-roll, a single take |
| The creator's own voice, music | offered once, with its price | never assumed |

## 1. Pick the donors (5 credits)

Say in one line what the study costs, the sum of the prices of the calls in steps 1, 2 and 4 as
their tools list them, then start it; do not ask, except which channel when `vidiq_user_channels`
says to ask. Call `vidiq_user_channels`, then `vidiq_channel_videos` with `videoFormat: "short"`
and `popular: true`. The donors are the two or three Shorts with the most views that are well
above the channel's typical Short (a `breakoutScore` above 1.5, or three times the median of the
list). With none, take donors from `vidiq_outliers` with `contentType: "short"` in the channel's
niche and say so. Go on to step 2 whatever the titles suggest, a presenter channel included.

## 2. Watch and read them (10 + 5 credits each)

Always watch the best donor, at least: a transcript has the words but not the form (how often the
shot changes, the look, who speaks on camera and when), and the script and the shots are written
to that form. Without the watch, the look is guessed and comes out wrong. If
`vidiq_watch_shortform_content` or `vidiq_job_poll` is not loaded, search the tools with the
pattern `^vidiq_watch|^vidiq_job_poll$` on its own; never skip the watch because a search missed
it. Start every watch first: `vidiq_watch_shortform_content` with the donor's Shorts URL and this
prompt, unchanged: "Shot by shot with timestamps: what is on screen, the look (style, palette,
lighting), framing and camera move, how it changes to the next shot, captions, music and sound.
Write down every spoken word, each line marked NARRATOR or CHARACTER (who). End with the hook in
the first 3 seconds, the story beats, the ending, and the look in one sentence a picture prompt
could reuse." While they run, call `vidiq_video_transcript` for each donor; then poll
`vidiq_job_poll` for the watches.

Only once the watch is in, judge the form. When the winners are a person on camera (a host
testing, cooking or talking to the lens), say so plainly: that form needs the creator, and a
generated copy of it does not work. Do not bend a presenter script; offer in one message what
can be made instead: a narrated Short that carries the idea, b-roll for their own edit, or a cold
open, each with its price.

## 3. Write the skeleton and the style sheet

From the best donor, checked against the others. Every field is a number or a quote:

- **Trigger:** the donor's mechanic as a template with one slot, such as "a person does an
  ordinary thing in the middle of [a famous crime]".
- **Hook:** the first sentence verbatim and its formula: usually the strangest moment, in the
  middle of the action, in the present tense, often a paradox.
- **Beat map:** one row per beat: its words, its job (hook, context, escalation, character line,
  turn, payoff, reframe), and the connector into the next ("But", "Then,", "Now").
- **Length:** words, seconds, words per minute. The new script lands within 10% of it.
- **Character lines:** how many, how long, where they fall, who says them.
- **Close:** the last line verbatim and its device (reframe, time jump, callback).
- **Style sheet:** the look in one sentence; shot types and camera moves; how often the framing
  changes; caption style; music and sound.

Show the skeleton to the creator in five lines or fewer.

## 4. Pick an idea that fits the slot (5 credits per search)

List ten ideas that fill the slot from the channel's niche; drop any the channel or the donors
already told. For the best three, call `vidiq_youtube_search` with `type: ["video"]`,
`videoDuration: "short"` and `order: "viewCount"`. Proof is several Shorts on that topic well
above the channel's typical views; unique is no strong Short that tells it in this form. Pick the
one with the best proof, check its search phrase once with `vidiq_keyword_research` at its listed
price, and give its evidence in one line. Never fake demand.

## 5. Check the facts

Every name, date, number and quote needs a source you opened with web search. Mark legend as
legend or leave it out. Keep the facts, each with its link, under the script.

## 6. Write the script to the skeleton

Beat by beat at the donor's word counts, with its connectors and rhythm, in the channel's voice as
the transcripts show it, in the audience's language. The first line states the astonishing fact
as a picture; the second beat raises the stakes; tension comes before the payoff; names, places
and numbers; the last line changes how the viewer sees the story. With a stated length, keep it,
at the donor's words per second (about 2.5 without a donor). Where the donors have character
lines, put the same number at the same places, each at most 12 words, marked `CHARACTER (who):`.
Until the video tool can voice a line between narration sentences, the narrator reads it as a
quote: in `narration` it is a quote with no label, and the shot's `prompt` says the speaker's
mouth stays closed. Add one ask (subscribe, comment, or follow) only when the creator asked for
one or named a goal that needs it. In `narration` every word is read aloud: no stage directions,
labels, emojis, or hashtags, and numbers and names written as they are said.

Show the whole script with its length against the donor's and the fact list. Measure it once with
`vidiq_before_stating_script_length`. More on the script is in
[Script guide](references/script-guide.md).

## 7. Make it

In the same turn as the script, call `vidiq_generate_video` with `quoteOnly: true`,
`aspectRatio: "9:16"`, `voiceover: "on"`, the narration character for character, `duration` set
to the stated length or else the script's measured running time, and:

- `prompt`: the style sheet, the opening shot that proves the hook, and the last shot that shows
  its payoff. Graphics use only numbers the script supports, and nobody speaks on screen under
  narration.
- `scenes`: your shots, at most 20, in order, the first proving the hook. Each covers one whole
  sentence of the narration, or a few short consecutive ones, and its `prompt` describes that one
  shot: the look sentence, the recurring people as described everywhere else, then what this shot
  shows. Give no shot a `duration`: a shot length keeps the tool from cutting each shot to its
  sentence. Where the tool lists `narrationFrom`, give each shot the first words of its first
  sentence there, exactly as `narration` has them.

Read the quote before you show it. Only where it says the narration was voiced first and each of
your shots is kept, cut to its own sentence, tell the creator their shots are made as written.
Otherwise say in one line how the tool planned it (how many scenes, how long, whose wording) and
that pictures may drift from the words. Keep a length the creator stated. Over 45 seconds or 300
credits, offer a demo first: the same call with the script up to its first turn and its shots, so
the creator judges look, voice and opening where a change is cheap. Start only on a yes, as the
quote's `message` says. When a result's `videoStatus` is `confirm` or `plan_needed`, nothing
started or was charged: relay its question or next step. Keep the returned `videoId`.

When the result shows the stills before the clips, look at them on one sheet and have redrawn any
that does not prove its sentence (a hidden prop, a wrong room, an extra person). When the clips
are in, offer a retake only for a shot that contradicts its sentence or changes a person or prop:
`videoId`, `scene`, and a `prompt` saying only what to change, at the price the result states.

## A script the creator wrote

Use it word for word in `narration` and make it at once: call `vidiq_generate_video` with the
creator's request and the look in `prompt` (the opening shot that proves the hook and the last
shot that shows its payoff), `voiceover: "on"`, `aspectRatio: "9:16"`, and `duration` only when a
running time was stated; leave out `scenes`, `model`, `resolution`, and `startWhole` unless asked.
The tool starts a priced first part and holds any rest for their yes; when they ask for a price,
set `quoteOnly: true` and start only after approval. If its hook is weak, offer one stronger
opening line in the reply to the start, as an optional change; never hold the video for it.

## What started, then the rest

Read what started from the result's `message`, never from a `planId` alone. It says one of three:

- **A preview started, the rest held.** Where the result says a card shows the video, do not
  poll: reply at once with the script being voiced, what started, what it charged, and what the
  rest costs, in the result's words (credits only as the result states them), and that the card
  shows the preview when it is ready, with the button for the rest; ask no separate question.
  Where it says this chat shows no card, poll `vidiq_job_poll` with the `videoId` until the
  preview is ready, then say the same with its link exactly as returned.
- **Part started, the rest held, no preview** ("Held, not charged"). Reply at once with the
  script being voiced, what started, what it charged, and what the rest costs, in the result's
  words, and ask for the yes to the rest. Promise no preview or button, and poll for none.
- **Everything started.** No second yes comes: package it in the reply to that start, as below.

On a yes to the rest, call `vidiq_generate_video` with the result's `planId` alone; never resend
a call because it is slow. Changes to the script or the look come after the start.

Package in one reply, to the full video's start or to the yes: what started and what it charged,
in the result's words; a title with the payoff in its first words (`vidiq_generate_titles` with
`type: "short"` helps); a two-line description with the topic's search phrase; and one offer to
post, through the card's Post button once the video is ready, or on the creator's word. Where a
card shows progress, do not poll or wait for the finished link. In a chat with no card, poll until
the result gives the link and include it. Never promise to come back later: you speak only when
the creator writes.

The finished video is put together by itself: never call `vidiq_compose` for it. A change after
the start goes to one scene: `videoId`, `scene`, and a `prompt` saying only what to change,
charged as a clip. A scene refused by content rules needs a new description from the creator,
never the same words. When credits fall short, offer only what the result offers. More cases are
in [Troubleshooting](references/troubleshooting.md). Changes to a scene, the voice, captions, or
music stay on this video through `videoId`; for a cut of the finished file, or frame-exact notes in
a review player, hand over to `vidiq-video-editing`.

## Post on the creator's word

Follow `vidiq-publishing`. First settle where it goes: `vidiq_social_account_list` for YouTube;
with several channels, ask which and use its exact `platformAccountId`; in the same question
confirm the title and ask the privacy. Then read the finished `videoUrl` with `vidiq_job_poll` and
the `videoId`, import it with `vidiq_video_upload` exactly as returned, and wait for its
`uploadId`. Only then call `vidiq_social_post_draft_create` with `text` set to the description (on
YouTube, `text` is the description), that `uploadId` as the video in `media`, and a YouTube
destination carrying the account, title, and privacy; show the draft and publish only on approval.
Call it posted only once `vidiq_social_post_status` shows the destination completed, with its
link. A card's Post button posts the title alone, without the description: when the creator wants
the description on the video, post from the chat as above.

## Do not

- Research, rewrite, or add to a request that brought its own script, shots, or controls.
- Write a channel's script before its donors are watched, or size it by a default instead of its
  donor.
- Copy a donor's story, names or lines; put a fact in without a source.
- Ask permission to get a quote, or hold the video for a hook suggestion.
- Paraphrase, trim, or polish the script in `narration`, or put spoken words in `prompt`.
- End the script on an ask the creator did not want, or put more than one ask in it.
- Suggest or add a motion graphic, intro, or title card the creator did not ask for.
- Leave out `voiceover`: state `off_user_declined` only when the creator refuses a voice, and
  `off_not_suited` for a visuals-only video, which this workflow does not make.
- Have anyone on screen speak under the narration.
- Quote a video price, length, voice, button, or result the tool did not state.
- Start a long video without first offering the demo; re-plan, rewrite, or start another video
  after the start unless the creator asks; resend a call because it is slow.
- Promise to come back later, or to send the link when the video is ready.
- Publish or schedule anything the creator has not approved as a draft.
