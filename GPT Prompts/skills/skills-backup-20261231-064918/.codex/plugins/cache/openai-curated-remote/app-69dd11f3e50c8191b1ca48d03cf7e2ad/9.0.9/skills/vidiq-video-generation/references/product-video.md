# Product video, ad and creator-style (UGC) video

Use this when the user wants a video that sells or shows a product or service: a product
video, an ad, a promo, or a creator-style video where someone talks to the camera about it.
Use only fields the listed `vidiq_generate_video` has; an older version follows its own
description.

## The product

- A real product of the user's: pass their photo of it, never a description of it in words.
  With a single opening shot of it, `startFrameUrl`. For a video where it appears in several
  scenes, or with presenter lines, `ingredients` (up to the count the tool's description gives;
  not together with frames).
- The name, price, offer, link and every claim, in narration and in spoken lines alike (taste,
  results, ratings, "best"), come from the user. Never invent a review, a statistic, a discount
  or a customer. Without facts, the words say what the viewer sees and the call to action.

## Ask once, at most

When the request lacks a photo of the user's own product or its name, ask for those in one
short message, adding "and anything it should say about it". Ask nothing else: choose the shape,
the format and the length yourself from the request and the rules below. When the user would
rather go on without a photo, the product is drawn from words: say it will look different from
theirs.

## Pick the shape

Choose from the request; a product named with no other cue is a narrated ad.

- **Product ad or promo (narrated)**: `voiceover: "on"` with `narration` you write, at the
  skill's word budget. Hook on the viewer's problem or wish in the first breath, then what the
  product does for them, one reason to believe from the user's facts, and a call to action they
  gave ("link in bio", "shop at ..."). The prompt names the opening shot (the product, or the
  problem it solves) and the last shot (the product in use).
- **Creator-style (UGC)**: a person on camera talks about the product, as in a creator's own
  video. `voiceover: "off_not_suited"`. Give each line its own scene: `spokenBy: "on_camera"`,
  the exact words in `spokenLine` (one short sentence, about 2.5 words a second of the scene),
  and `spokenLanguage`. Pass the product photo as `ingredients`, not as a start frame. The
  person is generated: do not present them as a real customer or the video as a real
  testimonial.
- **Product showcase (no words)**: `voiceover: "off_not_suited"`, a prompt of shots that show
  the product from its best sides and in use, with music.

Use `9:16` for a Short, Reel, TikTok or a vertical ad, `16:9` for a website or a YouTube ad,
unless the user said otherwise.

## Price first

An ad or UGC video written here is a new idea proposed in this chat: call with
`quoteOnly: true`, show the price, and start only on the user's yes, as the skill says.
