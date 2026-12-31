> **Before execution, read the [shared frame-rate contract](OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

# Resolve editing and interchange contract

> **Governing Skill:** [davinci-resolve-assembly](../skills/EDLFCPX/davinci-resolve-assembly/SKILL.md)

Apply this to all presenter, insert, graphics and combined workflows, including custom scripts. Current explicit user choices take priority. Retain project-specific safety, source-approval and editorial restrictions. Resolve conflicting instructions before using affected footage.

## Intake and delivery

Use decisions already provided. Ask only about choices that remain open for the requested stage.

- Visual mode — presenter only, partial B-roll, cue-based inserts, continuous checkerboard, motion graphics only, or hybrid. A presenter-only request can proceed before visual selection.
- Handoff — offline OTIO, direct Resolve assembly, or both. Offline work leaves Resolve unchanged. Never require OTIO as an intermediate for direct assembly.
- Original B-roll audio stays linked, enabled and unmuted at 0 dB clip gain with native mono, stereo or 5.1 channels. If an editorial document requests VO only or silence and the user has not resolved the conflict, ask once. Do not silently change summing, panning or template settings.

Keep project work under the project root. Use 01_Docs/Final and Archive, 02_Footage/{Camera,Narration,B-Roll,Stills}, 03_Transcripts/{Raw,Word_Cache,Edited,QA}, 04_Timelines/{Assembly,B-Roll,Motion_Graphics,Markers,Archive}, 05_GFX_Audio/Remotion, 06_Exports, 07_SEO/Thumbnails and .work as needed. Retain existing stable paths and canonical transcript files. Relink and verify before retiring any prior path.

## Speech is editorial evidence

The recording determines the words actually delivered. Use the locked script for narrative order, cue anchors and version selection. Preserve fluent paraphrases, deliberate repeats, complete asides, jokes, corrections of fact, additional explanations and recorded sign-offs, including those after the last script word. Never invent a CTA. Give an actual CTA a separate timing boundary. A missing visual cue leaves room for the presenter or an approved closing graphic. Never shorten speech to match visual coverage.

1. Keep raw microphone evidence and word IDs for every session including alternate openings and tails. Check the last spoken words and the first complete restart across every file boundary. Prefer the complete clean restart from its first word. Check for unique material before discarding older versions. Keep ambiguous speech for review. Do not splice incompatible script revisions.
2. Inspect the selected channel waveform, ASR, sidecar and surrounding speech before calling speech a hallucination. Empty subtitles, stock phrases, low confidence and missing script anchors are review signals only. Mark explicit decisions with kind adlib, aside or outro where applicable. Split mixed takes at verified boundaries before rejection. Include a specific reason for every rejection and review_evidence for any protected rejection, e.g. the source and time of a complete replacement or a user-requested removal.
3. Run the shared speech audit after final seam changes. Account for every excluded intelligible passage including trims. Compare raw speech islands with recognized words to catch ASR omissions. Preserve removed_speech_audit.csv, preserved_adlibs.json and ambiguous_takes.md in 03_Transcripts/QA/<stem> with the same revision. Missing original evidence means coverage is unverified. Unexplained removals block a clean result. Inspect the final CTA against the final readback separately.
4. Follow the shared cadence, phoneme and join-reel procedure. Report automated review separately from actual listening. Never certify pacing solely from transcripts.

## Layers and timing

For modular delivery use 01_Presenter.otio, 02_BRoll_Inserts.otio, 03_Motion_Graphics.otio and optionally 04_Combined.otio, or equivalent descriptive names. Generate only requested layers. Keep a common revision, origin, rate and end-exclusive duration, using real gaps for unused intervals and empty spacer tracks. Do not duplicate narration inside an inserts-only OTIO.

- Standard presenter V5/A5. Verify Track 6 channel 11 against the actual OBS recording. Use a synchronized, documented mono derivative if needed. A6 is a separate input. Preserve the existing legacy layout only when explicitly selected.
- Partial and cue-based inserts occupy V6/A3 on a single 1080 timeline. Graphics use the approved compositing tracks. Leave graphic intervals open and mark them in the insert layer.
- Full coverage alternates V1/A1 and V2/A2 continuously. Follow the Resolve assembly prompt for top/bot, bins, the HDR template and exceptions. Never apply continuous coverage rules to cue-based inserts.
- Before adding layers, compare the reviewed presenter against the original reference. For offline work use the latest supplied edit or snapshot and disclose if live comparison was unavailable. For live work read actual timeline rate, origin, ordered media paths, native source rates, source trims, record ranges, speed, routing and track state. A total duration difference alone never proves an outro extension.
- Use the comparison command below for normal-speed snapshots. Retimes, routing changes, missing sources and uncertain offsets require review. Confirm an appended or extended tail in context, refresh final words, cue sheet and end gaps. For internal differences remap from the affected edit, checking surrounding joins and downstream layers. Preserve manual changes. Recheck against the new reference before release.

## Spotting and library

Validate the script revision and align each cue to edited words. Check ambiguous matches, interpolated anchors and spoken variants manually. Use source IDs, editions and episode-local subtitles to locate candidate scenes. Inspect representative frames, both ends, shot changes and the full chosen action for character, context, timing, spoilers, incidental flashes and duplication. Contact sheets support discovery. Record the scope actually reviewed. Use multiple excerpts for distinct beats, avoid loops or stretching, and follow the specified fallback when no acceptable shot exists. Record every fallback, open interval, source path, source range, record range and narration anchor in the spotting sheet.

Reuse verified source metadata beside the library in _Editorial/<stable-source-id>/ when writable. Include the edition, fingerprint, absolute location, subtitles, rate, duration, picture dimensions, audio layout, letterboxing, verified zoom, scene index and contact sheets. Revalidate on media replacement. Keep project selections in 04_Timelines/B-Roll. Use Project Settings scaling and apply zoom only for verified bars.

## Resolve OTIO preflight

Run from EDLFCPX/speech_edit_engine. All custom OTIO writers must call speech_edit_engine.resolve_otio.write_resolve(timeline, output, pool=None) or send a draft through the separate-output command. Keep native absolute Windows paths and exact basenames including Unicode, square brackets, punctuation and repeated spaces. Use JSON escaping only. Reserve RFC-encoded file URIs for XML formats that require them. Never validate a Resolve OTIO by decoding its paths first.

~~~powershell
python -m speech_edit_engine.resolve_otio draft.otio --output ready.otio
python -m speech_edit_engine.resolve_otio ready.otio
python -m speech_edit_engine.resolve_otio ready.otio --pool pool.json
python -m speech_edit_engine.resolve_otio baseline.json --live reviewed.json
~~~

The pool file is a JSON array of exact File Path strings from all relevant bins. Snapshot JSON uses fps as a rational string, origin in frames and ordered events with source_path, src_rate as a rational string, src_in, src_out, rec_in, rec_out. Use common frame origins and half-open bounds. Any difference returns status 2 and requires reconciliation. Verify motion, routing and speed separately.

1. Offline file check — reopen the serialized file. Verify literal paths, no proxies, source bounds, real file identities, link groups and media streams. Compare source time in seconds and record bounds against the plan at each native rate. Check correct tracks, leading and trailing gaps, enabled states, A/V pairs, cue markers and total duration.
2. Resolve compatibility — compare exact paths against a Media Pool snapshot when available. If all match, reuse existing pool clips. If any fail, inspect import logs and path characters before relinking. Never assume the entire library is missing.
3. Live verification when authorized — read back each imported clip and link, online media, audio channels, gain, mute, track states, template settings, positions, scaling and end frame. Check playback at representative joins, cue starts and the ending. Report any untested checks. Preserve the original timeline during repairs.

## Completion report

Distinguish generated, offline validated, imported, live verified and listened/watched. Give raw and edited durations, retained and rejected recordings, ad-libs, CTA disposition, joins and unresolved findings. Report visual mode, source count, excerpt count, cue coverage, duration and percentage, graphics reservations, exceptions and audio routing. Include live timeline name, rate, revision comparison and media/track verification only when measured.
