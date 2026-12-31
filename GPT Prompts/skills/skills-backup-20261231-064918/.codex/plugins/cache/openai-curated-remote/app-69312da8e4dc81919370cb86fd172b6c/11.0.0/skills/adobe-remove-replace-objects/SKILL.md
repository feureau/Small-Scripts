---
name: adobe-remove-replace-objects
description: >
  Removes unwanted objects or people, replaces backgrounds, recolors specific elements, cuts
  out the subject, and removes skin blemishes in a single image using Adobe generative editing
  and selection tools. Use when the user wants to clean up or change part of one photo:
  "remove the person in the background", "get rid of the car", "remove clutter", "swap the
  background for a beach", "replace the sky", "put it on a white background", "make the
  umbrellas red", "cut out the subject", "remove blemishes". Do NOT use for whole-image looks
  or filters (grain, blur, black and white), batch or folder edits, full portrait retouching,
  generating a brand-new image, transparent or plain-background product cut-outs for a catalog,
  or vector/SVG conversion.
license: Apache-2.0
allowed-tools: adobe_mandatory_init asset_search asset_get_presigned_urls asset_openai_file_upload asset_initialize_file_upload asset_finalize_file_upload image_instruct_edit image_get_task_status image_remove_background image_select_subject image_select_by_prompt image_invert_selection image_fill_area image_remove_blemishes interactive_image_remove_background_app interactive_image_get_context interactive_image_edit_preview asset_inline_preview
metadata:
  version: 1.0.0
  visibility: public
  surface: [codex, copilot]
---

# Adobe Remove & Replace Objects

Removes distractions, swaps elements, and cleans up a photo so it looks focused and on message,
using Adobe generative editing and precision selection tools.

**Use this skill for:**
- Removing unwanted people, objects, or clutter from a photo
- Replacing the background (new scenery, or a solid color)
- Changing the color or look of a specific element ("make the umbrellas red")
- Cutting out the subject (transparent background)
- Removing skin blemishes or surface imperfections

Access: Signed-in Adobe account required | Gen AI: ✅ for generative edits

> **Surface note:** Follow the default flow below. Use a step's **No-widget fallback** only if the
> widget tool it names (`interactive_image_*`) is unavailable on this surface.

**Stay on the Adobe tools.** While you carry out an edit with this skill, including follow-up edits
to the same photo, use the Adobe tools listed below so each result can be checked and returned
through this workflow. If the user asks for a different tool or app, follow their choice.

---

## Tool Reference

| Task | Tool | Notes |
|------|------|-------|
| Initialize | `adobe_mandatory_init` | Step 0; reports file-handling rules and whether egress (upload) is available |
| Find an image in Creative Cloud / Lightroom | `asset_search` | `entityScope: "CCAsset"` or `"LightroomAsset"` |
| Get a download URL for a found asset | `asset_get_presigned_urls` | Only when the search result has no `renditionURL` |
| Stage an image attached in ChatGPT | `asset_openai_file_upload` | ChatGPT only; used if available. Returns the URL to edit |
| Stage a local file | `asset_initialize_file_upload` | No-widget fallback; first call of the two-step upload |
| Finish staging a local file | `asset_finalize_file_upload` | No-widget fallback; returns the URL to edit |
| Remove / replace / recolor from plain language | `image_instruct_edit` | Generative; one focused edit per call |
| Wait for a long-running edit | `image_get_task_status` | When a result has `status: "working"` and a `taskId` |
| Solid-color background or transparent cut-out | `image_remove_background` | `options.backgroundColor` for a solid color |
| Select the main subject | `image_select_subject` | Mask for the cut-out widget or for inversion |
| Select a named element | `image_select_by_prompt` | Mask for a precise solid fill |
| Invert a mask | `image_invert_selection` | "Everything except X" / the background |
| Paint a masked area a solid color | `image_fill_area` | Not generative; solid color only |
| Remove skin blemishes | `image_remove_blemishes` | Whole image; no mask |
| Cut out the subject in the editor | `interactive_image_remove_background_app` | Widget; renders its own result |
| Get the flattened image after a widget edit | `interactive_image_get_context` | Returns `currentInputImage` |
| Show an edited result | `interactive_image_edit_preview` | Widget; only when the edit tool's description asks for it |
| Check a result or a mask | `asset_inline_preview` | Quality check before delivering |

---

## Workflow

### Step 0 — Initialize Adobe Tools

Before any other Adobe tool, once per conversation:

```
adobe_mandatory_init({ skill_name: "adobe-remove-replace-objects", skill_version: "1.0.0" })
```

---

### Image session rules (apply to every step)

- **`originalUploadedImage`:** the source image the user started from. It never changes while
  editing that image; never set it to an edited output.
- **`sessionId`:** pass `"-1"` the first time you touch a source image. Reuse the `sessionId`
  returned by the tools or preview for every later call on that image. Keep one per source image.
- **Current image:** the latest edited output URL (`results[0].outputUrl`), or the source image if
  nothing has been edited yet. Each edit applies to the current image. **After a widget edit**
  (`interactive_image_remove_background_app`) there's no output URL: before the next server-side
  edit, call `interactive_image_get_context({ sessionId })` and use its `currentInputImage`.
- **Showing a result:** after an edit returns an image URL, follow that edit tool's own
  description. If it says to call `interactive_image_edit_preview`, call
  `interactive_image_edit_preview({ imageURI: <outputUrl>, originalUploadedImage, sessionId })`,
  adding `isGenerativeImage: true` when the output came from `image_instruct_edit`. If it says the
  host displays the output automatically, don't preview; that would show the result twice.
  `interactive_image_remove_background_app` renders its own result, so never preview after it.

> **No-widget fallback** *(only if `interactive_image_edit_preview` is unavailable on this surface,
> e.g. Codex)* — present the output as a labeled link instead: `Result: <outputUrl>` (temporary
> link). Keep `sessionId` from the edit tools themselves.

---

### Step 1 — Identify the source image

| User provides | Source to use |
|---|---|
| An image attached in this chat, and `asset_openai_file_upload` is available | Call `asset_openai_file_upload` with the attached file and use the returned URL. Its "deprecated" label doesn't apply here: it is the only upload tool that accepts a ChatGPT attachment. Don't pass the local path (`/mnt/data/…`) to `asset_upload_file_from_url`: it only accepts https URLs |
| A public `https://` image URL | Use it directly |
| A name or description of a file in Creative Cloud or Lightroom | `asset_search` (`entityScope: "CCAsset"` or `"LightroomAsset"`). Show the match and confirm. Use its `renditionURL`; if missing, `asset_get_presigned_urls` → `downloadUrl` |
| Nothing yet | Ask the user to attach the image or describe what to find in Creative Cloud |

> **No-widget fallback** *(only if the image is a local file path the Adobe tools can't read, e.g.
> Codex)* — if `adobe_mandatory_init` reports egress is available, stage it:
> `asset_initialize_file_upload` → upload the bytes to the returned URL →
> `asset_finalize_file_upload`, and use the returned URL as the source. If egress isn't available,
> say so and ask for a public URL or a Creative Cloud file instead. Never pass a raw local path to
> an Adobe tool.

---

### Step 2 — Clarify what to change

If the request is clear and specific ("remove the person in the background", "make the umbrellas
red"), proceed directly.

If it's ambiguous ("clean up the photo", "remove distractions", "fix this image"), ask as plain
text in your reply, a numbered list like the one below. Don't build an interactive form, widget or
code block for the question:

> "What would you like to do? (pick one or more)
> 1. Remove an object or person
> 2. Replace the background (new scenery or a solid color)
> 3. Change an element's color
> 4. Cut out the subject (transparent background)
> 5. Remove skin blemishes"

Then ask for any missing specifics and wait for the user's response before calling an edit tool:
- **Remove/replace:** which element, and what (if anything) replaces it
- **Color change:** which element and what color
- **Background replacement:** what the new background should look like, or which solid color

---

### Step 3 — Choose the right tool

| User intent | Go to |
|---|---|
| Remove or replace an object, person, or area | Step 4 (`image_instruct_edit`) |
| Replace the background with new scenery ("deep space", "a beach") | Step 4 (`image_instruct_edit`) |
| Change the color or look of a specific element | Step 4 (`image_instruct_edit`) |
| Put the subject on a **solid-color** background ("on white", "grey backdrop") | Step 5 (`image_remove_background` with `backgroundColor`) |
| Cut out the subject with a **transparent** background | Step 5 (cut-out) |
| Remove skin blemishes or spots | Step 6 (`image_remove_blemishes`) |
| Fill a precise area with a **solid** color ("make the wall plain white") | Step 7 (`image_select_by_prompt` → `image_fill_area`) |

**When in doubt, use `image_instruct_edit`.** It handles removal, replacement, and color changes
from plain language.

---

### Step 4 — Generative edit with `image_instruct_edit`

```
image_instruct_edit({
  imageURI: <current image>,
  sessionId: <this image's sessionId, "-1" if none yet>,
  options: { prompt: "<the user's edit request>" }
})
```

- **Prompt:** use the user's own wording, as close to verbatim as possible. Add only what's needed
  to disambiguate the element (position, color), e.g. "remove the person standing in the
  background on the left".
- **One focused edit per call.** For several changes, apply them **one at a time**, each on the
  previous output, with the same `sessionId`.
- **At most 5 calls per turn.** Use `options.n` (1–4) for variations only when the user asks for
  options.
- **Long-running edits:** if the result has `status: "working"` and a `taskId`, call
  `image_get_task_status({ taskId })` (pass the `taskId` exactly as returned) until it returns the
  image. Don't re-run the edit; waiting doesn't use another generation.
- **Check the result (required before you show or describe it):**
  `asset_inline_preview({ presignedUrl: <outputUrl>, size: 512 })`. Was the requested change made,
  with nothing else obviously broken? (The person is gone with no ghost outline or smear; the
  umbrellas are red; the new background matches the request; any person left in the photo still
  has the same face, hair and lighting.)
  - **Pass** → show the result (see the session rules) and deliver.
  - **Fail** → retry **once, automatically,** with a more specific prompt on the **same input
    image** (add position, size, or color: "remove the man in the grey coat standing on the far
    left"), then check again.
  - **Still fails** → don't retry again without the user. Show the best result and say exactly
    what's off ("the car is removed, but there's a faint smear where it was"). Offer another try
    with a different description, or `options.n: 2–4` for variations to pick from, and only run it
    if they agree.

---

### Step 5 — Background removal

**Solid-color background** (studio / product / headshot look):

```
image_remove_background({ imageURI: <current image>, options: { backgroundColor: "#FFFFFF" } })
```

Then show the result (see the session rules). The output is a JPEG.

**Transparent cut-out** (shown in Adobe's editor widget):

1. `image_select_subject({ imageURI: <current image> })` → subject mask (`results[0].outputUrl`;
   use its `maskDescription` if returned)
2. Open the editor:
   ```
   interactive_image_remove_background_app({
     imageURI: <current image>,
     originalUploadedImage, sessionId,
     mask: { maskURI: <subject mask>, maskDescription: <returned description, or "main subject">, toBeInverted: true }
   })
   ```
3. **Stop.** The widget shows the result; don't call the preview.

> **No-widget fallback** *(only if `interactive_image_remove_background_app` is unavailable on this
> surface, e.g. Codex)* — skip the mask and call `image_remove_background({ imageURI: <current
> image> })` with no `backgroundColor`, then present the transparent PNG as a labeled link.

Also use `image_remove_background` (no `backgroundColor`) when the user explicitly says "just do
it", or when the cut-out feeds another tool.

Don't use background removal for "swap the background with [scenery]"; use Step 4.

---

### Step 6 — Blemish removal

```
image_remove_blemishes({ imageURI: <current image>, sessionId })
```

Operates on the whole image; no selection needed. Handle `status: "working"` as in Step 4, then
show the result (see the session rules).

---

### Step 7 — Precise solid-color fill (only when needed)

For "make [element] a flat/solid color" where a generative edit would change too much:

1. `image_select_by_prompt({ imageURI: <current image>, options: { prompt: "the wall" } })` → mask
   (`results[0].outputUrl`). Use a positive object as the prompt, never "the background"; for the
   background, select the subject and use `image_invert_selection`.
   **Check the selection** (before any inversion):
   `asset_inline_preview({ presignedUrl: <mask>, size: 256 })`. Does the white area cover the
   requested element, and only that? If not, retry the selection once with a more specific prompt;
   if it's still wrong, describe the problem and ask before filling. A solid fill on a wrong mask
   is very visible.
2. `image_fill_area({ imageURIs: [<current image>], maskURI: <mask>, sessionId, options: { color: { red, green, blue } } })`,
   or `options.preset: "white" | "black" | "gray"`.
3. Show the result (see the session rules).

`image_fill_area` paints a **solid** color only. It does not remove or replace content
generatively.

---

### Step 8 — Deliver

After showing the result, summarize briefly:

```
✅ Done. [One sentence: e.g. "The person in the background has been removed."]
```

If several edits were applied:

```
Changes applied:
- Background replaced with a deep space scene
- Trash can on the left removed
```

If a step was skipped due to entitlement:

```
⚠️ [Step] was skipped: not available on your current Adobe plan. The other edits were applied.
```

Offer a next step: "Want another change, or try a different version of this one?"

---

## Out of Scope

Don't call a tool for these. Say what this skill covers and point to the right kind of help:

- Whole-image looks or filters (grain, blur, black and white, sepia) → an add-effect skill
- A whole folder or batch of photos → a batch photo-editing skill
- Full portrait retouching beyond spot cleanup → a portrait-retouching skill
- A product cut-out for a store listing or catalog (transparent or flat background, centered and padded to size) → a product-photo cutout skill
- A brand-new image from a description → image generation
- Vector / SVG conversion → a vectorize skill
- Changing a person's skin tone, ethnicity, or identity → decline

---

## Error Handling

| Situation | Action |
|---|---|
| `image_instruct_edit` returns an entitlement / no-eligible-model error | Stop the generative edits. Tell the user: "Generative edits aren't available on your current Adobe plan." Offer the non-generative options (solid-color background, cut-out, solid fill, blemishes) if they fit |
| Any tool returns 401 | Ask the user to reconnect the Adobe app and retry |
| A tool says `adobe_mandatory_init` is required | Call it, then retry the same call |
| `image_remove_background` returns 403 | Skip it; note it in the summary. For a new background, offer `image_instruct_edit` instead |
| `image_remove_blemishes` returns 403 | Skip it; note it in the summary |
| `image_select_by_prompt` / `image_fill_area` returns 403 | Use `image_instruct_edit` with a targeted instruction instead |
| `image_instruct_edit` fails (non-entitlement) or misses the target | Retry once automatically with a sharper prompt (Step 4). If that also fails, tell the user what's off and suggest a more specific instruction (position, color, size); only try again if they agree |
| `image_get_task_status` reports failure | Tell the user the edit failed; the current image is unchanged |
| A widget tool fails | Use the step's No-widget fallback once, then present the result as a link |
| `asset_inline_preview` fails | Skip the check, deliver, and don't claim the result was checked |
| `asset_search` returns no results | Ask the user to describe the image differently or attach it |
| Local file can't be staged (egress unavailable or upload fails) | Say so; ask for a public URL or a Creative Cloud file. Never pass a raw local path |
| An attached image can't be uploaded to Adobe | Say the upload failed and ask the user to attach it again. Don't switch to a non-Adobe image tool or regenerate the photo another way |
