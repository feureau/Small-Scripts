# Write a Short's narration

The script is the narration, word for word: `vidiq_generate_video` makes the voice first and cuts
the pictures to it. Every word you write is heard, and every sentence is something to show.

## Size

- A Short for a channel takes its best donor's length: its words and words per minute, within
  10%. A story with no channel: about 150 to 250 words, 60 to 100 seconds. A stated length is
  kept, at the donor's pace (about 2.5 words a second without one). A creator's own script keeps
  its own length. YouTube treats an upright video of up to three minutes as a Short.
- Measure the final words once with `vidiq_before_stating_script_length` and report the runtime
  as an estimate. The finished video's real length comes from the voice; the result states it.
- Write natural sentences of varied length, each naming something to show (a hand, a tool, a
  place, a result), so its shot has a subject. Where the tool plans the shots itself, the picture
  changes at each sentence end, and at a comma, semicolon, colon, or dash where the voice pauses
  with at least 6 words on each side of it. No lists of bare noun phrases.

## Shape

1. **Hook, first line.** The strangest moment, stated as a picture, in the middle of the action
   and in the donor's form: it is the first shot, and the preview. No greeting, channel name, or
   "in this video".
2. **Body.** The stakes rise beat by beat, in the order the viewer needs them, with names, places
   and numbers; tension comes before the payoff.
3. **Payoff and close.** Deliver what the hook promised; the last line changes how the viewer sees
   the story (the donor's device: a reframe, a time jump, a callback).

## An ask only when the creator wants one

By default the script has no call to action. Add one ask, as its last line, only when the creator
asked for one or named a goal that needs it, such as more subscribers or more comments; never more
than one. Give it a reason and keep it to one breath of at most 9 words:

- **Subscribe** for a goal of subscribers: "Subscribe for one fix like this every week." A
  narration that asks viewers to subscribe can show an animated Subscribe button over those words;
  mention it only once the result or card shows it.
- **A comment question** for a goal of comments: "Which one would you pick? Tell me below."
- **A follow, or a pointer** to something the creator already has, such as a longer video. Name
  it; do not promise a link the post will not carry.

## Write for the voice

- Write in the audience's language; the narration is spoken in the language it is written in.
- Write numbers, units, and names the way they should be said.
- Leave out stage directions, speaker labels, emojis, hashtags, and on-screen text cues: anything
  in `narration` is read aloud. Put the look in `prompt` instead.
- Keep claims to what the creator can stand behind; a Short's speed does not prove a method is
  quick.

## Worked example: the creator's own script

A personal-finance creator pastes a script and asks for a Short from it:

> Hi everyone, today I want to talk about the fifty thirty twenty rule.
> Fifty percent of your pay goes to needs.
> Thirty percent goes to wants.
> Twenty percent goes to savings and paying off debt.
> If your rent alone takes half, start with the twenty and build from there.
> Which part is hardest for you? Tell me in the comments.

The assistant starts the video with their words at once: the `narration` is their script exactly,
greeting included. In the reply to the start, beside what started and what the rest costs, it
offers one change, once: open on the payoff instead of the greeting, for example "Split every
paycheck in ten seconds", which would start a new, charged first part with that line.
The comment question is the creator's own line, so it stays; the assistant adds no ask of its own.
The call is:

```json
{
  "prompt": "A YouTube Short explaining the 50/30/20 budgeting rule. Look: a clean flat-lay desk, cash split into three glass jars, a calculator, soft natural light.",
  "narration": "Hi everyone, today I want to talk about the fifty thirty twenty rule. Fifty percent of your pay goes to needs. Thirty percent goes to wants. Twenty percent goes to savings and paying off debt. If your rent alone takes half, start with the twenty and build from there. Which part is hardest for you? Tell me in the comments.",
  "voiceover": "on",
  "aspectRatio": "9:16"
}
```

The call names no duration, scenes, model, or resolution: the voice sets the length and the tool
plans the shots.
