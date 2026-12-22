# Implementing mixed frame rates across the video editing pipeline

**Implementation update** — Use the [active runtime contract](OTIO_Frame_Rate_Contract.md) and [engine commands](../../Programming/speech_edit_engine/README.md) for current behavior. The design below includes proposals beyond the implemented CFR path.

## Qualification record

The engine passed 50 unittest cases including 169 pairs of rates with 1,000 events each. Live tests used Resolve Studio 21.2.2.9, synthetic 320×180 progressive movies with PCM audio at 24, 60, 120, 24000/1001 and 60000/1001, five two-second nominal presenter selects and a linked overlay. Tested combined OTIO in separate matching projects and rendered 640×360 QuickTime ProRes 422 Proxy files. FFprobe decoded the following counts and verified constant presentation spacing and matching stream durations.

| Requested FPS | Decoded frames | Video and audio seconds |
|---|---:|---:|
| 24000/1001 | 240 | 10.010 |
| 24 | 240 | 10.000 |
| 60000/1001 | 600 | 10.010 |
| 60 | 600 | 10.000 |
| 120 | 1200 | 10.000 |

- Mixed-rate direct video append at 60 used exclusive native endFrame. Subtracting one shortened the test clips. Matching project settings were essential. A 60 project imported other-rate OTIO files using 60 despite the source clock.
- The live 60p HDR template has 12 video and 13 audio tracks. V7 contains Film Look Creator and V8 contains const_sat_den. This supersedes the tentative archive inference below. Verify grade coverage and locate a free image track.
- On the tested 60p timeline the still default was 300 frames. SetRightOffset shortened one to 110 frames successfully.
- Both OTIO and corrected FCP7 XML imported the 120p CLI cutaway at frame 6 for 110 record frames with a 60-record-frame left offset. Linked audio matched. XML required a sequence video format block. Standalone presenter XML used V1/A5 and combined XML used V5/A5 plus V6/A3.
- The engine uses explicit record_fps on the cutlist. A standalone timing.json loader, native VFR editing, direct speed effects, a separate modern FCPXML writer, DF export and universally qualified codec combinations remain outside this tested path. The TC helper supports 29.97 and 59.94 DF calculations. Interchange uses NDF. Real presenter ASR, long-form listening, HDR grade parity, paired production canvases and actual Remotion output still require project-specific checks.

**Design and migration guide · proposed timing contract v2 · first production target 60/1 progressive**

This is an implementation plan. Existing prompts and engine behavior remain in force until their replacements pass the gates below. All new fields, flags, filenames and interfaces below are proposals unless identified as existing. No existing edit needs to be migrated to keep working.

## 1. Deliverable and scope

A single edit can use independent native rates for presenter recordings, movie inserts, gameplay, stock and generated media. Support a separate record rate and one or more delivery rates. Preserve real-time motion, speech, pitch, channel routing, HDR/SDR intent and editorial pacing. Make intentional slow motion explicit. Build 60p first, preserve the established 24p workflow, and qualify additional combinations individually.

Use arbitrary positive rational rates in calculations. Establish a capability table per installed Resolve build, template, OS, codec, resolution, color mode and interchange adapter. Distinguish calculation support, successful import, successful live assembly and verified rendered output. An unsupported output must never be silently rounded to a nearby rate. Treat interlaced material, telecine, reverse playback, freezes and speed ramps as separate mappings requiring detection and an explicit handling path. This guide covers progressive video and positive constant speed.

**Repository map** (paths relative to this guide)

- [Engine](../../Programming/speech_edit_engine/speech_edit_engine/) and [tests](../../Programming/speech_edit_engine/tests/). Run commands from the package root one level above the Python modules.
- [Shared speech contract](OTIO_Shared_Speech_Editing_Engine.md), [Resolve interoperability](OTIO_Resolve_Interoperability.md), [B-roll usage](BROLL_PIPELINE_USAGE.md) and [prompt installation](README_Update.md).
- [Direct Resolve prompts](../DaVinci%20Resolve/), [templates and presets](../../DaVinci%20Resolve/).
- Installed Resolve developer documentation under `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\`, especially README.md and DaVinciResolveScript.pyi. Check against the actual running version.

## 2. Baseline and reproduction targets

| Observed during inspection | Consequence and required regression |
|---|---|
| timing.py accepts a record rate but defaults to 24. takes.py writes [24,1]. revise.py, seams.py, broll.py and verify.py remap without consistently passing the rate. | A good 60p proposal can revert on a later revision. Test every stage, including a no-op rewrite. |
| 121 source/record pairs of 1,000 ordinary synthetic events each matched expected total duration when the helper received the target rate explicitly. | Preserve exact cumulative math. This tested totals only, without media or Resolve. |
| 120 adjacent one-frame 120p events targeting 24p produced 120 output frames instead of 24. | Remove unconditional minimum-one-frame expansion. Test collapsed cuts. |
| String 59.94 parsed as 2997/50 and 119.88 as 2997/25. | Separate human-readable labels from exact metadata fractions. |
| broll.py derives src_out by adding rec_dur, multiplies seconds by 24, and defaults to 44 record frames. | At 60p a five-second cue could request 12.5 seconds of 24p movie. |
| probe.py uses r_frame_rate and packet counts. Audio and seam code use fixed frame windows. | Verify decoded PTS and convert editorial durations before measuring. |
| export.py has distinct presenter and combined OTIO timing strategies. XML, EDL and verify.py contain fixed rates and hour offsets. | A writer and its verifier can agree on the same wrong result. Verify independently. |
| Archive inspection found true 24 and 60 rates in both HDR and SDR pairs, with 25 track objects each. Only 24p HDR showed two named video objects, 1_Film Look Creator and 1_const_sat_den. | Confirm live grading and routing equivalence. Track counts alone cannot establish parity. |
| Several DNxHR, H.265, ProRes and TikTok presets store RecordFPS 24. Some AV1 presets store 60. | Inspect the effective job after loading each preset and verify the encoded file. |

Before implementation record the current Git revision and working changes, installed dependency versions and existing test output. Preserve untracked prompt files. Create separate fixture projects and output directories. Freeze an approved legacy edit with cutlist, source identifiers, transcript, seam audit, cues, exports, screenshots and reference frames. Never use a production timeline as a scratch fixture.

## 3. Intake and authoritative data

For a new project inherit both clocks independently from primary A-roll. Explicit record and output overrides affect their respective clocks. For an existing timeline inspect actual settings first. If requested and existing clocks differ, plan a separate conform, preserving the original. A delivery-only request may leave the timeline unchanged. A requested 60p means 60/1. Distinguish 59.94 explicitly. Never infer a project clock from the first library clip.

Proposed `timing.json` next to the canonical cutlist, embedded or resolved into each immutable cutlist revision:

```json
{
  "timing_version": 2,
  "record_fps": [60, 1],
  "record_origin": {"frame": 0, "timecode": "00:00:00:00", "nominal": 60, "drop_frame": false},
  "canvas": {"width": 1920, "height": 1080, "scan": "progressive", "color": "HDR"},
  "audio_sample_rate": 48000,
  "default_speed": [1, 1],
  "sampling": "nearest",
  "graphics_rate": "inherit_record",
  "rounding": "cumulative_half_up",
  "deliveries": [
    {"id": "master60", "fps": [60, 1], "mode": "native"},
    {"id": "review24", "fps": [24, 1], "mode": "sample_master"}
  ]
}
```

Keep one record rate. Use the existing record_fps name throughout the engine. Resolve UI aliases such as timeline_fps at input only. Bind template, render preset and measured capability IDs to the project run. Validate dimensions and any delivery-specific crop, color, codec, audio layout and timecode overrides independently.

**Source registry.** Key by stable media ID and stream index. Store exact path, identity/version, detected and interpreted rates, CFR/VFR state, decoded frame count, presentation time base, first PTS, exclusive end PTS, optional PTS index reference, source TC origin and DF flag, native resolution, scan, pixel aspect, color and each audio stream's index, sample rate, start PTS, time base, layout and channel mapping. Preserve unknown values explicitly. For stills use an image identity and intended record hold. For proxies store original ID and reversible time mapping.

Proposed normalized CFR event on a continuous 60p timeline (an excerpt beginning at 100 seconds):

```json
{
  "event_id": "movie-004",
  "source_id": "movie-A",
  "source_path": "F:\\media\\movie-A.mp4",
  "src_rate": "24/1",
  "src_in": 2400,
  "src_out": 2520,
  "playback_speed": "1/1",
  "rec_in": 6000,
  "rec_out": 6300,
  "rec_dur_frames": 300,
  "track": "V1",
  "link_group": "movie-004",
  "anchor_word_id": "w190"
}
```

Keep existing event fraction strings compatible. Derive any duplicated numerator/denominator fields from the same value and reject disagreement. For VFR use explicit PTS endpoints with stream time base and frame-index references. Keep source selections, stable word IDs, unrounded editorial anchors and requested speed authoritative. Derived frame counts and displayed decimal seconds are disposable. Store the source registry revision, cutlist revision, timing fingerprint and parent revision in each dependent plan.

### Rate parsing and validation

- Parse integer rates and numerator/denominator pairs exactly using Fraction. Reject zero, negative, nonfinite, boolean and incomplete values. Treat unknown probe output such as 0/0 as unresolved.
- Normalize known UI labels 23.976, 29.97, 47.952, 59.94 and 119.88 to 24000, 30000, 48000, 60000 and 120000 over 1001 respectively. Apply identical label handling to string and numeric UI inputs. Preserve authoritative metadata fractions such as 2997/50. Do not snap arbitrary nearby rates. Store original text and provenance.
- Interpret decimal input times through Decimal or Fraction from the source text. Never multiply frame counts by rounded display rates. Restrict floats to external APIs and check their read-back values.
- Validate settings before consuming plans. Reject stale or missing timing in v2. Only the explicit legacy reader can supply a historically verified 24/1 default.

## 4. Mapping algorithms

Use half-open intervals [in, out) throughout. Zero-based record positions exclude the Resolve origin. Apply origin once in the relevant adapter. Keep frame index, frame count, source seconds, record seconds, sample index, PTS tick and TC label distinct.

Let S be source frames/second, R record frames/second, D delivery frames/second and v source seconds consumed per second of playback. At 50% speed v = 1/2. For nonnegative rational x use H(x) = floor(x + 1/2). Handle signed offsets separately with documented ties away from zero.

```python
from fractions import Fraction as F

def nearest(x):
    return (2 * x.numerator + x.denominator) // (2 * x.denominator)

def reference_boundaries(events, record_rate):
    elapsed = F(0)
    boundaries = [0]
    for e in events:
        speed = F(e["playback_speed"])
        assert speed > 0
        if "pts_in" in e:
            span = (e["pts_out"] - e["pts_in"]) * F(e["time_base"])
        else:
            span = F(e["src_out"] - e["src_in"]) / F(e["src_rate"])
        assert span > 0
        elapsed += span / speed
        boundaries.append(nearest(elapsed * record_rate))
    return boundaries
```

This reference assumes validated events and an exact Fraction record_rate. It returns repeated boundaries deliberately. For continuous A-roll derive each duration from consecutive boundaries. Adjacent cuts share one boundary. Keep cumulative error at each boundary within half a record frame. Explicit gaps are separate elapsed intervals. Independent overlays use absolute anchors rather than a continuous packing cursor.

**Collapsed events.** If two boundaries coincide, first merge adjacent continuous samples of the same source, speed, routing and effects where editorially safe. Otherwise evaluate which visual event is visible at the output sample, preserve protected audio separately and report affected IDs. Escalate incompatible protected beats for editorial review. Never shift subsequent material to conceal a collapse.

**Source selection.** For speech protection use floor(start × S) and ceil(end × S), clamped to verified bounds and reviewed against neighboring rejected speech. For ordinary visual cuts use documented nearest sampling. For VFR binary-search ordered presentation intervals. Use a final exclusive endpoint from verified duration. A missing terminal timestamp requires explicit handling.

**Words.** Map source word time t through the containing kept event using ideal record start + (t − source start) / v. Intersect with kept source first, clamp to actual record bounds, and use floor/ceil for coverage. Split or flag words crossing cuts. Prevent empty or duplicated words. If actual conform boundaries supersede the plan, version the reconciled map and regenerate dependent cues. Preserve exact seconds for subtitles.

**Worked checks.** 24,000 frames at 24000/1001 last 1,001 seconds and occupy 60,060 frames at 60. At 120/1, 600 frames last five seconds and occupy 300 frames at 60, or 600 frames at half speed. Five seconds at 24000/1001 equal 119.880… source frames. Selecting 120 spans 5.005 seconds. Preserve the requested record interval and record the residual. Never equate both frame counts.

## 5. Probe, sync and speech pipeline

Use a cheap inventory pass and escalate to a decoded scan for ambiguous, VFR, long, suspect or qualification sources. Example PowerShell commands for the future operator:

```powershell
$media = 'F:\media\fixture.mkv'
ffprobe -v error -show_streams -show_format -of json "$media"
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames,time_base,start_pts,duration_ts,r_frame_rate,avg_frame_rate -of json "$media"
ffprobe -v error -select_streams v:0 -show_frames -show_entries frame=pts,best_effort_timestamp,duration,pict_type,interlaced_frame -of json "$media"
```

1. Identify the intended video stream, excluding cover art. Inspect start offsets, rate declarations, time bases, rotation, fields and stream metadata. Compare decoded frames against packet and duration estimates. Packet counts alone cannot establish native frame bounds.
2. Inspect decoded presentation order. Compare timestamps to a rational CFR grid allowing container tick quantization, including alternating tick durations. Long-term residuals, duplicates, gaps, reversals or discontinuities require investigation. Equal average and nominal rates alone cannot establish CFR. Cache a compressed monotonic index for VFR and record any repairs.
3. Normalize all streams to one media epoch. For a video-relative audio time t the corresponding sample is H((t + video_start_seconds − audio_start_seconds) × sample_rate), with signed handling. Preserve real leading gaps and skip/priming information. Avoid applying the offset twice after extraction. Validate with known flash/click pairs.
4. If direct VFR conform cannot reproduce the selected PTS, use a separately approved CFR intermediate, retaining original media, time map, full audio routing, color, duration and provenance. Validate the intermediate before switching references. Never reinterpret playback rate just to satisfy a template.
5. Reuse source-only Whisper evidence when media, extraction, offsets, channel selection and model are unchanged. Keep the existing CUDA and review requirements. Preserve 16 kHz analysis copies separately from full-band edge audio and production audio.
6. Perform thresholding and seam searches in seconds or samples. Keep the 5 ms RMS hop. Convert each duration to analysis windows once. Source-side protection uses the local source rate. Timeline transitions use R. Handle 48 kHz at 60000/1001 as 800.8 samples per frame using absolute sample boundaries. Avoid rounding 800.8 repeatedly.
7. Re-run chronological take decisions, rejected-speech exclusion, speaker-specific bridge checks, seam reconstruction, independent listening review and final sync checks after a cut revision. Review long holds, first consonants, sibilants, breaths, final syllables, quiet words and adjacent dropped takes. Distinguish listening pending from passed.

### Duration migration table

Prefer the existing explicit time where present. For frame-only creative values preserve the original reference ratio until the last conversion. These defaults remain subordinate to measured natural delivery.

| Function | Reference | Intent | 60p example | 120p example |
|---|---|---|---:|---:|
| Natural pause | 29f shorthand | 1.20 s | 72 | 144 |
| Outside RMS guard | 3/24 s | 125 ms | 8 | 15 |
| Pre / post roll | 2/24, 3/24 s | 83.33 / 125 ms | 5 / 8 | 10 / 15 |
| Sentence tail | 6/24 s | 250 ms | 15 | 30 |
| Minimum speech chunk | 5/24 s | 208.33 ms | 13 | 25 |
| Bridge dip | 8–10/24 s | 333–417 ms | 20–25 | 40–50 |
| Short-word scan | 40/24 s | 1.667 s | 100 | 200 |
| Spike length | 2–5/24 s | 83–208 ms | 5–13 | 10–25 |
| Seam search seed | ±150 ms | exact time | ±9 | ±18 |
| Smooth Cut | 4–6/24 s | 167–250 ms | 10–15 | 20–30 |
| B-roll minimum | 44/24 s | 11/6 s | 110 | 220 |
| Anchor tolerance | ±8/24 s | ±1/3 s | ±20 | ±40 |
| Rapid spoken list | 1–2.8 s | per item | 60–168 | 120–336 |
| Presenter visibility | 20–25 s | editorial reminder | 1200–1500 | 2400–3000 |

Frame examples use nearest half-up. Compare thresholds in exact time. Use ceil for strict minima, floor for strict maxima, outward for coverage. For migration parity test a 29-frame gap at 24p explicitly since it exceeds 1.20 seconds. Keep legacy behavior in v1. Document the v2 threshold decision and review changed joins.

Do not scale genuine counts such as four QA images, 24 audio channels, one decoded frame of media availability, track numbers, batch sizes, or an actual one-frame gap. Search also for implied units such as px/f, walk limits, negative keyframe offsets, hardcoded hour values and frame-field validation.

## 6. Engine implementation by dependency

| File in speech_edit_engine | Change and completion check |
|---|---|
| timing.py | Introduce validated timing context and rate-label parser. Require explicit R in map_cutlist_record_intervals, derive_source_frames_for_record_dur and map_word_to_record inside v2. Replace fixed frames_to_tc with rate-aware TC conversion. Preserve half-up arithmetic. |
| schemas.py | Extend fraction pair helpers, validate v2 on read/write, normalize before compute_revision_fingerprint. Include origin, DF, speed, interpreted rate, PTS mapping, routing, source identity and policy versions. Hash delivery settings separately. |
| cli.py, __main__.py | Resolve timing at entry and pass it down. Update help and examples. Add proposed --timing PATH and --record-fps N/D at creation, --min-seconds for B-roll. Keep --min-frames as explicit record units, mutually exclusive with seconds. Reject mismatched overrides on a bound revision. |
| probe.py, extract.py | Record verified presentation and audio epochs. Remove guessed 24000/1001 fallback and single-rate NTSC detection. Verify source bounds and extraction zero. |
| audio_utils.py, transcribe.py, align.py | Keep sample/second precision through evidence, chunking, blips, word alignment and cache keys. Audit frame-based fallback defaults. |
| takes.py, seams.py, bridges.py | Replace fixed roll, coalescing, walk and RMS limits. Pass R on initial decisions and remaps. Replace target_frames_at_24 reporting with milliseconds and labeled frame equivalents. |
| revise.py, reconstruct.py, audit.py | Preserve timing across revisions. Rebuild expected audio using exact source offsets and speeds. Detect unsupported speeds before emitting a misleading reconstruction. Compare sample duration and seam positions independently. |
| scenes.py, broll.py | Carry source ID, source rate/PTS and absolute record anchors through scene detection, mining, QA, repair, bounds checking, spotting sheets and export. Remove all equal-span assumptions. |
| export.py | Update export_otio, export_broll_otio, export_xml, export_broll_xml, export_edl, export_edited_words_and_srt, export_edit_report and export_all together. Pass one revision and capability set to every writer. |
| resolve_otio.py | Preserve path safeguards and rate/origin comparison. Compare normalized rates, speed, offsets, links and PTS where applicable. Permit tail extension only if old events are unchanged and elapsed extension agrees. |
| verify.py | Remove local RECORD_FPS and 86400. Validate actual file metadata, source selections and reconstructed placement with an independent oracle. Handle requested, unsupported, skipped and failed deliverables separately. |
| README.md, tests/ | Document project creation, v1 compatibility, migrations, commands, limitations, expected output and qualification evidence. |

**Existing CLI sequence.** Inspect each command with `python -m speech_edit_engine <command> --help`. Keep the existing stage options and artifact layout. Apply timing at probe → extract → transcribe → align → propose-takes → apply-decisions → refine-seams → reconstruct-dialogue → audit → export. Repeat downstream stages after rewrite-cutlist. Keep B-roll and live revisions tied to the same approved revision. Proposed flags above need implementation before use.

## 7. B-roll, images and motion graphics

### Movie inserts and checkerboards

1. Keep the [batch input](broll_batch_template.json) human-editable. Preserve anchor, episode_code, src_in_sec, narration, justification and trigger_tag. Resolve episode_code to an unambiguous library ID. Allow exact source PTS or frame overrides with units. Reject inconsistent duplicate coordinates.
2. Resolve anchor words against the current edited-word revision. Disambiguate repeated phrases by stable word ID and context. Snap to approved cuts or vocal pauses within elapsed tolerance. Establish absolute record start/end. Respect minimum visible time, presenter gaps, adjacent cues and end of program. If limits conflict, shorten only by explicit policy or return a conflict.
3. For a fixed cue with N record frames request elapsed source span N × v / R. Select an actual source start and derive the end from that span using S or the PTS index. Retain requested and realized spans and residual. Confirm the chosen presentation samples cover every record frame. Reject insufficient handles or any source/scene/episode ceiling breach. Trim record coverage in the adapter or use a verified intermediate if native append cannot express it.
4. Check scene boundaries, repeated footage, forbidden regions, subtitle alignment and original source audio. For linked movie audio take the same elapsed window with stream offsets. Preserve channel selection. At altered speed require explicit mute or approved audio processing.
5. Sample four distinct representative visible source frames where possible, including the first and last displayed samples. Never sample exclusive out. Seek to a preceding keyframe and decode to the requested presentation time. For short cues report fewer unique samples. Keep intentionally dark shots reviewable.
6. During broll-fix shift only the allowed source window within the approved scene and ceilings. Recompute source out and QA, preserving record anchors. Revalidate overlaps, V1/V2 and A1/A2 checkerboard, links and both duplicated timelines. Write rate-labeled spotting sheets showing source TC, record TC, seconds, residual, reason and review status.

### Images

Use word or pause anchors in seconds. Quantize each shared edge once. Derive gap, entry and exit offsets, holds, transform keyframes and transition handles at R. Keep one-frame still availability separate from visible duration. Validate the existing negative Dynamic Zoom keyframe offsets against exported native Resolve examples at zero and hour origins. Never assume −86400 encodes an hour without verifying that field.

Probe short still behavior with durations 1, 119, 120, 121 and five seconds ±1 frame at each target rate. Inspect actual duration and neighboring items. If Resolve pads a still, use a tested trim or exact-duration render and re-read placement. Preserve transparent edges, scaling, PiP, grade order, crop and safe areas.

### Remotion and Remocn

Use the record rate for native compositions. Retain each component's authoring rate explicitly. Remocn registry units use 30 fps where documented. Legacy hand-authored instructions use 24. Never scale twice. Calculate the composition length as rec_out − rec_in. Shorten or redesign animation phases if the cue cannot accommodate them.

```tsx
const frame = useCurrentFrame();
const {fps, durationInFrames} = useVideoConfig();
const boundary = (n: number, base: number) => Math.round(n * fps / base);
const entranceEnd = boundary(16, 24);
const registryEnd = boundary(30, 30);
const exitStart = durationInFrames - boundary(14, 24);
const driftPx = 7.2 * frame / fps;
```

Use absolute phase boundaries to prevent cumulative stagger rounding. At 60p a legacy 1–3f anticipation becomes approximately 3–8f, 16f entrance becomes 40f, 3–5f stagger becomes 8–13f and 12–16f exit becomes 30–40f. Pass actual fps to spring functions. Keep physical damping and stiffness unless the design changes. Convert oscillation frequency, noise, blink, particle lifetimes, motion blur and typewriter timing to seconds. Budget TransitionSeries overlaps using the actual transition duration. Check local versus global frame origins in nested sequences.

For fractional rates pass the supported numeric representation at the library boundary and inspect encoded timestamps. If the renderer cannot produce the exact clock, render deterministic numbered frames and encode them at the intended rational rate in a verified separate step. Preserve frame count and color. Avoid inheriting a 30/60 renderer preset accidentally.

Register horizontal and vertical compositions. Verify first frame, last frame, peak readability, exit and anchor against dialogue. Render video-only ProRes 4444 for alpha or ProRes 422 for opaque cues where qualified. Check actual alpha interpretation, premultiplication, pixel format, color tags, resolution, exact count, start PTS and rate before import. Cache by timing, component, props, assets, fonts, canvas, renderer version and color settings. Plan for 2.5× as many frames at 60 as 24 and 5× at 120, then benchmark actual storage and render time.

## 8. Resolve integration and qualification

### Templates

| Rate | HDR | SDR |
|---|---|---|
| 24/1 | 1. Assembly 24p HDR.drt | 1. Assembly 24p SDR.drt |
| 60/1 | 1. Assembly 60p HDR.drt | 1. Assembly 60p SDR.drt |

For 24000/1001, 60000/1001, 120/1 and other requested clocks, qualify a matching template or a documented equivalent creation path before production. Do not assume an imported DRT inherits project FPS. If no matching configuration is verified, preserve the offline plan and mark live assembly pending. Never edit the original archive in place.

1. In a disposable project record Resolve version, template identity, project and timeline settings, timeline start frame and TC, DF, playback rate, mixed-rate policy, monitoring rate, input scaling and color management. Use the locally supported settings methods. The installed documentation describes SetSettings and timelineFrameRate with supported DF suffix. Read back the effective values after setting, importing and activating.
2. Compare 24p and 60p templates in the UI. Inventory actual 12 video and 13 audio tracks expected by the prompts, names, order, types, lock state, enable state, buses, FX, gain, sends, routing, channel mapping and adjustment layers. Confirm whether Film Look Creator and const_sat_den are present or equivalent elsewhere. Compare matched HDR frames and scopes. If missing, rebuild on a versioned copy with equivalent settings, coverage and grade order. Validate SDR separately.
3. Establish a tiny append fixture with numbered frames at each S, a nonzero source in, known flash/click, linked audio and a nonzero timeline origin. Try one-frame, two-frame, long and interior-trim ranges. Measure which source samples were actually used and whether endFrame is inclusive for that path. Record any interpretation of frame units and fractional offsets. Repeat for video-only, audio-only, linked and still paths.
4. Translate canonical [in,out) once at the adapter boundary. Set startFrame/endFrame in the verified source units and recordFrame in the verified record coordinate system. Apply the origin once. If inclusive endpoints are demonstrated use out − 1 in the appropriate native unit. Never apply that adjustment globally. Test recordFrame and markers independently.
5. Batch with existing conservative limits. Verify returned item count and identity, GetStart, GetEnd, GetDuration, media path, source trim, links and active tracks after each batch. Record measured versus planned boundaries. On a mismatch isolate the first offending item and retry in scratch. Never compensate by shifting the rest of the timeline.
6. Verify continuous V5/A5 presenter links and optional independent A6 without channel spill. Check alternating linked V1/A1 and V2/A2 cutaways, V7 images, V8 grade or validated legacy V6, V9 overlays. Preserve the actual template mapping where different. Extend approved grade coverage to program end only on the working copy.
7. Build the paired -top and -bot edits from the same validated revision. Retain the established 1920×1080 and 960×1080 example or approved dimensions, scaling, HDR settings, Fairlight routing and start. Check both end frames, corresponding source selections, head/tail, motion keyframes and overlays. Validate any separate vertical output with its own canvas.
8. Snapshot live revisions including source ID, paths, rates, speed, source and record bounds, origin and links. Classify matched, appended tail, extended tail or reconform. Rebuild affected transcript, markers, visuals and checks after changes. Save only approved working timelines and retain original names and IDs in the run log.

### Cadence policy

| Conversion | Default at speed 1 |
|---|---|
| 24 → 60 or 24000/1001 → 60000/1001 | Alternating two and three displayed samples per source frame, phase dependent |
| 24000/1001 → 60 | Timestamp sampling with periodic cadence adjustments |
| 30 → 60 or 60 → 120 | Two samples per source frame |
| 120 → 60 or 120 → 24 | Every second or fifth source sample at matching phase |
| 60 → 24 | Uneven sample spacing, check pans and motion |
| 60 ↔ 60000/1001 | Maintain duration and sample by time, inspect corrections over long clips |

Use nearest sampling as the proposed default. Record the phase convention used by the actual adapter. Review cuts and titles before enabling optical flow or blending. Keep optical interpolation off by default for film inserts, animation, text and graphics. At 120 → 60, 50% speed doubles duration. At 120 → 24, 20% gives five times duration. Require explicit speed and audio treatment. Preserve original pitch for normal playback.

## 9. Timecode, subtitles, interchange and delivery

### Timecode

Store exact FPS separately from nominal integer counting rate and DF flag. Use a tested library for supported formats or an independently verified integer implementation. For NDF start at nominal × (3600h + 60m + s) + ff. At one hour expect 86,400 for 24, 90,000 for 25, 108,000 for 30, 180,000 for 50, 216,000 for 60 and 432,000 for 120 nominal. These are label offsets. A fractional NDF clock does not track wall time exactly.

For qualified 30000/1001 DF and 60000/1001 DF skip 2 or 4 labels at the start of every minute except multiples of ten. Subtract skip × (total_minutes − floor(total_minutes/10)) from nominal count. Reject illegal labels. At minute one 00:00:59;29 advances to 00:01:00;02 at 29.97 DF and 00:00:59;59 advances to 00:01:00;04 at 59.94 DF. At ten minutes allow ;00. One hour is 107,892 or 215,784 frames respectively. Test inverse conversion, midnight rollover and multi-day offsets. Preserve day count internally. Do not invent a 120p DF or two-digit frame-field convention. Qualify each target application.

**Markers and text.** Use source TC origin for source labels and record origin for record labels. Keep sequence-local presentation seconds for SRT and YouTube. Round absolute edited times to milliseconds once, carry into minutes/hours, enforce positive intervals and check collisions. Deduplicate chapter seconds, retain approved opening and closing rules, preserve Blue Shorts markers and unrelated markers. Read back actual marker positions using the adapter's coordinate convention. Test 00 and 01 hour origins without heuristics based on magnitude.

### Format-specific adapters

- **OTIO.** Use the shared resolve_otio.write_resolve path and preserve native absolute Windows paths, Unicode and repeated spaces. Set global_start_time according to the agreed interchange origin at R. Use native available_range with media origin and true bounds. Derive source_range from source media time, gaps and transition offsets from record time. Explicitly model speed where the importer supports it. Native durations and quantized record durations can differ. Preserve both in the sidecar, reconcile parent ranges in elapsed time, and validate actual imported edges. Metadata alone does not force placement. If rounding changes cuts use direct verified assembly or a separately validated intermediate. Never relabel native frame numbers as record frames.
- **FCPXML.** Treat as a separate optional writer. Use rational seconds and distinct format resources, e.g. frameDuration="1/60s" or "1001/60000s". Map asset start, clip start, offset and duration to the correct parent coordinates. Preserve asset TC and rate-conform behavior. Validate against the selected format version and reimport.
- **FCP7 xmeml v5.** Existing XML path. Set sequence, TC, clip and file rates explicitly. Use nominal timebase and supported ntsc flag independently for each rate. Sequence start/end and media in/out must follow that dialect's units. Test mixed-rate conversion, audio links and embedded TC with a native reference export. Never label this writer FCPXML.
- **CMX 3600.** Qualify supported rates, reel IDs, FCM, source TC, record origin, frame digit widths, event limits and speed representation. Detect collisions in shortened reel names. Test more than 999 events. If mixed clocks or high frame fields cannot round-trip, mark the requested EDL unsupported and retain the canonical plan and verified outputs. Do not report full success when a required format failed.
- **Verification.** Parse the emitted document independently. Compare per-event identity, source bounds, placements in seconds and frames, actual rates, linked audio, program end, marker origin and media existence. Include a deliberately wrong-rate file in negative tests. Import representative outputs into empty matching scratch timelines and compare their live snapshots.

### Delivery

Prefer a native master at the primary delivery clock. For each secondary output choose sample_master for a cadence conversion or reconform for native motion, revised graphics and precision. For a reconform regenerate from original source selections and ideal anchors at D. For sampling a finished master use H(master_frames × D / R) as the target duration in frames and document any muxer endpoint policy. Avoid repeated conversions. A 24p intermediate cannot recover discarded motion.

Load the selected preset, inspect effective render FPS, dimensions, codec/profile, color, bit depth, range, alpha, audio layout, sample rate, bitrate, keyframe interval and render range. Derive temporal encoder settings in seconds where appropriate. Check throughput and disk space with a short representative render. If Resolve cannot render the requested rate directly, use a qualified separate timeline or a documented conversion of a verified master. Record the method. Check decoded video frame count, actual rational time base and PTS cadence, first/last samples, audio duration after codec priming, sync flashes, color and channel routing. A preset filename or nominal header alone is insufficient.

## 10. Prompt-by-prompt change list

Create a future shared runtime document `OTIO_Frame_Rate_Contract.md` in EDLFCPX after the engine behavior is proven. Link it from every active entry point and the installation instructions. Keep this implementation guide separate from runtime prompts.

| Existing document | Required edit |
|---|---|
| OTIO_Shared_Speech_Editing_Engine.md | Replace fixed 24000/1001 → 24 assumptions in section 4. Preserve pacing, exact cumulative elapsed time, PTS and review precedence. |
| OTIO_Resolve_Interoperability.md | Extend snapshot, origin, speed, rate qualification and live read-back rules. |
| OTIO_FCPXML_EDL_Talkinghead_Auto_Edit_Pipeline.md | Replace fixed rate, frame guards, source defaults, SRT, markers, TC hour math, frame-field bounds and export validation. |
| OTIO_FCPXML_EDL_Adaptive_Visual_Narration_Pipeline.md | Propagate the selected rate through presenter and visual plans, mixed sources and optional formats. |
| OTIO_FCPXML_B_Roll_Spotting_Pipeline.md | Use verified library rates, PTS, elapsed snap tolerance, record clock and matching template. |
| OTIO_FCPXML_Minimal_B_Roll_Intercut_Pipeline.md | Inherit approved edited timeline and SRT timing, remove fixed global_start_time rate. |
| BROLL_PIPELINE_USAGE.md and broll_batch_template.json | Document time-unit inputs, stable source references, CLI defaults, ceilings, repair and reports. |
| OTIO_Image_Sourcing_and_Insertion.md | Update OTIO gap, transition, still, keyframe, visibility and import examples. |
| OTIO_Remotion_Motion_Graphics_Pipeline.md and Remotion_Prompt_Showcase_Reference.md | Distinguish component, composition and delivery rates. Include duration and render verification. |
| README_Update.md | Install shared contract and compatible engine version together. Keep old examples explicitly labeled. |
| DVR_Editing.md | Query active settings, adapt speech guards, preserve source audio and handles. |
| DVR_Timeline_Assembly_From_Plan.md | Replace fixed settings, cursor math, equal span assertion and fixed still workaround. Require calibrated endpoints and paired read-back. |
| DVR_Movie_Inserts_Frame_Accurate-B-Roll Creation.md and DVR_Movie_Inserts_Frame_Accurate-B-Roll Editing.md | Normalize scene lookup, source timing, template selection, A/V links and checkerboard duration. |
| DVR_Image_Sourcing_and_Insertion.md | Use actual timeline, elapsed list rhythm and verified still lengths. |
| DVR_Visuals_Images_and_Motion_Graphics.md | Replace FPS whitelist, fixed grade/template assumptions and duplicated timing rules. |
| DVR_Remotion_Motion_Graphics.md | Update entry/exit, stagger, velocity, word tolerance, composition metadata, alpha renders and import duration. |
| DVR_Dual_Format_Horizontal_Vertical.md | Preserve clock, origin, links and equal endpoints across canvases. |
| DVR-Shorts Chapter Markers.md | Bind markers to current revision and convert seconds relative to actual origin. |

Audit active documents and code for 24, 23.976, 24000, 86400, 29f, 44f, 120f, frame literals, division by FPS, tc helpers, fps defaults and equal-span assertions. Review each match in context. Leave historical prompts, channel counts, examples and genuine sample counts intact. Add a regression lint allowlist with explanations.

## 11. Migration, cache validity and rollback

1. Preserve v1 artifacts and the original project. Inventory source IDs, templates, original media interpretation, existing frame origins and user edits. Record checksums and application versions. Never overwrite the last known good revision.
2. Load legacy files through a separate reader. Verify evidence for 24/1 record timing, source rates and source TC. Resolve ambiguity against the actual timeline and source probes. If only old record frames survive, preserve positions as old_frame / old_rate and flag lost precision. Never reconstruct exact source PTS from rounded SRT alone.
3. Write a new v2 revision with parent ID, timing metadata and a migration report. Rebuild from native selects and original word evidence. Classify legacy overrides as source-bound, time-bound or intentional frame-bound. Recheck manual joins, shot ceilings and hand-placed cues before accepting.
4. Re-run first at the old rate and compare approved v1 results. Explain differences due to changed thresholds, corrected timing or bugs. Then conform at 60/1 into separate outputs. Compare the two by elapsed time and source content.
5. Use an atomic publication step only after checks. On failure preserve the failure report, return to the previous manifest and project copy and keep new artifacts isolated. Never load v2 output into a v1 writer that assumes 24.

| Change | Reuse when equivalent | Rebuild |
|---|---|---|
| Record rate only | Source probe, audio, ASR, source words, source scene index | Record map, edited words, SRT, cue plans, graphics, markers, timeline, exports, QA |
| Delivery-only preset | Approved edit and native master | Specific render and delivery verification |
| Source identity, interpretation or PTS | Unaffected sources | Affected selections, timing and downstream artifacts. Reuse audio evidence only after proving its mapping unchanged. |
| Audio channel, offset, model or extraction | Unaffected evidence | Relevant audio analysis, alignment, joins and descendants |
| Manual cut or retime | Original media and source evidence | Affected interval and later cumulative positions, cues, graphics, exports, review |
| Color or canvas | Approved timing if unchanged | Layout, grade, renders, visual and output checks |

## 12. Test plan and release gates

### Local baseline and repeatable arithmetic test

Run in a working engine environment with its existing dependencies. These are suggested commands for implementation. The guide itself does not install dependencies or run the production pipeline.

```powershell
Set-Location 'F:\GitHub\Small-Scripts\Programming\speech_edit_engine'
python -B -m speech_edit_engine --help
python -B -m pytest -q -p no:cacheprovider
```

Use the following reference harness against the current helper signature. Update the call when introducing the new context. This expands the original sweep to 13 × 13 rates and checks every prefix. It deliberately excludes collapsed intervals, which have separate tests.

```python
from fractions import Fraction as F
from speech_edit_engine.timing import map_cutlist_record_intervals

rates = list(map(F, ("24000/1001", "24", "25", "30000/1001", "30",
                     "48000/1001", "48", "50", "60000/1001", "60",
                     "100", "120000/1001", "120")))
for s in rates:
    events = [dict(src_in=0, src_out=17+i%137, src_rate=str(s))
              for i in range(1000)]
    for r in rates:
        result = map_cutlist_record_intervals(events, r)
        assert len(result) == len(events)
        total = previous = 0
        for src, out in zip(events, result):
            total += src["src_out"]
            expected = int(total * r / s + F(1, 2))
            assert (out["rec_in"], out["rec_out"]) == (previous, expected)
            previous = expected
```

### Test ownership and failure injection

| Existing suite or proposed addition | Minimum cases |
|---|---|
| test_timing.py | UI label versus exact fraction, invalid metadata, half ties, all rate pairs, alternating rates and speeds, nonzero source in, 120 one-frame cuts → 24 total or explicit conflict, TC boundaries, 2-hour drift. |
| test_audio_and_seams.py, test_bridges.py | Same waveform at multiple rates, onset and tail guards, 1.20 s threshold ± one sample, quiet consonants, retained pauses, rejected words, channel offsets and sample alignment. |
| test_broll.py | 24 → 60 five-second cue 120 → 300 frames, 120 → 60 cue 600 → 300, fractional residuals, ceiling near EOF, repeated anchors, black repair, scene and word revision changes. |
| test_export_and_pipeline.py | Native and combined exports, SRT millisecond carry, link IDs, drop-frame labels, 01 origin, invalid frame fields, intentional wrong rate, media bounds and unsupported formats. |
| test_hardening.py | Missing rate, stale fingerprint, no-op revision, malformed PTS, nonmonotonic source, probe fallback, legacy import, rollback and cross-project cache collisions. |
| test_resolve_delivery.py | Rate/origin mismatch, changed speed, appended and extended tails, duplicate timelines, source paths and unexpected preset overrides. Mock tests require separate live qualification. |
| New fixture integration tests | VFR, decoded PTS, flash/click sync, still padding, composition render cadence, alpha, mixed audio, real Resolve append and round-trip checks. |

### Real media qualification

Generate numbered or time-stamped progressive fixtures with distinguishable shot boundaries, known black intervals, frame counters, flash/click pairs near head, middle and tail, alternating audio channels and a visible marker at each second. Include short files, a long source with internal trims, OBS multitrack material, a staggered audio start, VFR footage, transparent graphics and native 24p movie material. Use a controlled script and expected timestamps independent of the pipeline. Record exact source hashes and ground truth.

| Source | Record | Delivery | Purpose |
|---|---|---|---|
| 24000/1001 | 24 | 24 | Existing workflow and long drift |
| 24000/1001, 24 | 60 | 60 | Film cadence and source selections |
| 60 | 24 | 24 | Downsampling and voice continuity |
| 60 | 60 | 60 | Native master and graphics |
| 120 | 24, 60, 120 | Matching each | Real-time HFR and explicit slow-motion variants |
| 60000/1001 | 60 | 60 | Long fractional correction |
| 60 | 60000/1001 | 60000/1001 | Reciprocal conversion and DF/NDF |
| Mixed | 60 | 24, 60 | Compare master sampling against native reconform |
| Mixed | 120 | 120 | Codec, template, TC and throughput capability |
| VFR | 60 | 60 | Direct PTS versus verified intermediate |
| 25, 30, 48, 50, 100, 120000/1001 | 60 and matching where supported | Matching record | Additional qualification |

Run zero and one-hour origins, HDR and SDR, paired canvases and supported interchange paths. Include an unchanged 24p control. Run long tests with thousands of joins and deliberate one-frame shifts. Inspect a head, middle and tail excerpt plus each flagged seam. For each failed pair record whether the cause is arithmetic, application, template, codec or format.

### Pass criteria and evidence

- Exact expected integer boundaries for continuous conform and no unapproved gaps, overlaps, dropped protected events or accidental speed changes. Each ideal cumulative boundary within half a record frame. Verify selected source sample against the documented sampling policy.
- Planning audio arithmetic within half a sample for nearest absolute sample boundaries. For rendered flash/click checks use expected displayed flash and decoded audio after accounting for priming. Investigate deviations over one output frame, any growing drift, lost channels or audible defects. Check exact PCM offsets separately. A passing duration alone cannot establish synchronization.
- Read-back matches requested rational cadence within time-base quantization, frame count, origin, resolution, channel layout and codec. Any container padding or codec delay must be measured and explained. No accidental preset conversion.
- Rate-labeled QA evidence includes source inventory, timing manifest, engine revision, template fingerprint, capabilities, review decisions, per-event expected/actual differences, media probes, before/after samples, seam audio, live snapshots, imported exports and final render report. Mark each stage passed, failed, unsupported or pending. Do not silently waive a required deliverable.

### Implementation sequence

1. **Freeze baseline and add failing tests.** Preserve 24p evidence and reproduce mixed-rate errors.
2. **Implement timing and schema.** Pass rate parsing, cumulative, collapse, timecode, origin and migration tests.
3. **Implement probe and speech.** Demonstrate rate-independent decisions and sample sync. Confirm revision stability.
4. **Implement B-roll and interchange.** Pass source-bound, read-back and deliberate bad-file tests.
5. **Implement images and graphics.** Verify durations, cadence, visual phase, alpha and framing.
6. **Qualify Resolve and delivery.** Resolve HDR parity, endpoint semantics, still behavior and presets. Prove 24 and 60 first. Publish a capability table for other combinations.
7. **Activate prompts together.** Install the shared runtime contract, update both families and examples, run one complete project from source to master, archive evidence and retain rollback. Keep unqualified paths explicitly pending.

## 13. References and open decisions

- [Blackmagic Design Resolve Studio capabilities](https://www.blackmagicdesign.com/products/davinciresolve) describes the Studio 120 fps ceiling. Validate each timeline and encoder combination locally.
- [Apple timing attributes](https://developer.apple.com/documentation/professional-video-applications/timing-attributes) describes rational seconds in FCPXML.
- [FFmpeg frame rate filter](https://www.ffmpeg.org/ffmpeg-filters.html#fps-1) documents duplication and dropping. [FFprobe reference](https://ffmpeg.org/ffprobe.html) covers streams, packets and decoded frame inspection.
- [Local API reference](C:/ProgramData/Blackmagic%20Design/DaVinci%20Resolve/Support/Developer/Scripting/README.md) and [type declarations](C:/ProgramData/Blackmagic%20Design/DaVinci%20Resolve/Support/Developer/Scripting/DaVinciResolveScript.pyi) describe the installed interface.

**Open until live qualification:** equivalent grading in 60p HDR, exact append endpoint behavior, still preference versus fixed padding, actual fractional Remotion encode behavior, high-rate EDL/XML compatibility, codec-specific 120p rendering and source/timecode handling above 99 frame labels. These are test obligations, not claims of live support.
