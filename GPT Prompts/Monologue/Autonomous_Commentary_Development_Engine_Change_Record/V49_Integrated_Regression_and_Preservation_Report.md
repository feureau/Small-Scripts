# V4.9 regression and preservation report

**Validation status:** standalone V4.9 generated and mechanically verified against a reconstructed V4.8 baseline. Exact identity with the original pasted V4.8 is unverified. The earlier same-session targeted editorial trials are retained below. This is not an independently run model evaluation or a human performance trial.

## 1. Actual sources reopened

- `Autonomous_Commentary_Development_Engine(2).txt`: actual V4.3.1, not V4.8. The latest V4.8 source is the long pasted user message. It was used to choose exact governing sections and anchors. It cannot be opened as a byte stream in the available runtime. The earlier file was not used as a substitute for the V4.8 operational architecture; see the integration follow-up for the later reconstruction.
- `TADC_V48_Under20_Teleprompter.txt` and `TADC_V49_Under20_Teleprompter.txt`: both actual manuscripts, compared by ordered normalized thought groups. SHA-256 values in the new Appendix B match the files. All 30/31 groups examined in the comparative output, including changed and unchanged regions.
- `TADC_V49_Evidence_and_Recording_Notes.md`, `TADC_V49_Revision_Blueprint.md`, `TADC_V49_Scene_Bank.csv`, `TADC_V49_Fandom_Interpretations.csv`, `TADC_V49_Protected_Material.csv`: preparation and manuscript-bound evidence. These records retain the historical fandom access status; this upgrade did not reopen every original discussion or independently validate fandom prevalence.
- `GLITCH - AMAZING DIGITAL CIRCUS.srt`: all nine main episodes parsed. All 31 scene-bank windows checked; 731 listed cue instances matched episode, start/end timestamps and normalized cue text, with zero mismatches. Text matching does not establish audiovisual actions or every speaker identity. No video/audio inspected.

| Measurement | V4.8 recording script | V4.9 recording script |
|---|---:|---:|
| Whitespace words | 2,212 | 2,200 |
| Thought groups | 30 | 31 |
| Nonempty lines | 294 | 273 |
| Mean line width (characters) | 42.612 | 45.007 |
| Fast estimate (150 WPM + 2 min) | 16:45 | 16:40 |
| Central estimate (140 WPM + 2 min) | 17:48 | 17:43 |
| Slow estimate (130 WPM + 2 min) | 19:01 | 18:55 |

Seven complete normalized paragraphs match (V4.8 P1, P5, P16, P19, P25–26, P30 to V4.9 P1, P5, P17, P20, P27–28, P31). The whole last thought group is unchanged after whitespace normalization. These are actual content checks, not proof of full semantic preservation through all changed passages. New case uses actual measurements; the prior presenter calibration is not upgraded empirically.

## 2. Mechanical merger tests

The tests use a deliberately synthetic V4.8 structural fixture with all planned anchors, protected sentinels, required historical-case labels, and the full five legacy reference blocks taken from the older attached file solely as test data. The fixture is **not the full original V4.8 text** and is not a deliverable. These tests demonstrate the transformation mechanics, not successful application to the actual V4.8 source. The actual older input was separately tested and rejected.

| Test | Observed result |
|---|---|
| LF fixture: all 19 operations; reverse equality; all five reference blocks and EXECUTE unchanged | PASS |
| CRLF fixture: preservation and line ending roundtrip | PASS |
| UTF-8 BOM fixture: preservation and BOM roundtrip | PASS |
| Actual older uploaded V4.3.1 rejected | PASS |
| Missing insertion anchor rejected | PASS |
| Duplicate insertion anchor rejected | PASS |
| Already upgraded input rejected | PASS |
| Partial application rejected | PASS |
| Missing reference end marker rejected | PASS |
| Mixed newlines rejected | PASS |
| CLI writes/reopens output, preserves input, refuses overwrite | PASS |

The merger code passed Python syntax compilation. It executes all nineteen declared operations, checks ordered section and reference markers, requires unique anchors, rejects wrong version/partial application and compares protected blocks and restored bytes. It does not claim to authenticate all content of a user's input by title alone. Once the real V4.8 file is supplied, the same checks can establish exactly what changed. These tests were performed before the reconstruction follow-up. A fingerprint, complete mechanical diff and final artifact SHA-256 are now available for the reconstructed source and integrated result, not for the original unexported chat text.

## 3. Targeted editorial regression trials

These are actual comparative readings and newly written short textual alternatives, not fresh independent executions of the complete new prompt. The tests address the new governing rules; the TADC manuscripts are not rewritten or relabeled. Quotation examples below are either actual manuscript passages or clearly labeled candidates. Same-session judgments are provisional and contextual.

### 1. Inherited thesis and audience progression

V4.8 P2: “I think some of the most misunderstood lines in the show make more sense when you stop asking what these characters really feel and start asking what they want the other person to believe.” This is clear and coherent. It gives the interpretive method before the audience encounters the evidence. V4.9 P2 instead asks whether Ragatha mocked lost friends, Jax used Pomni and Caine made him press the button. The later movements can now fulfill actual questions. A viable direct alternative for a different presentation is the original P2; no need to suppress a useful early verdict. For the particular disputed-dialogue promise, the V4.9 opening more directly establishes the inquiry. New Sections 1 and 3 ask the model to compare the performance routes, not treat a mature thesis as a ready-made script. **Textual judgment: supports the added capability; no retention comparison.**

### 2. Credible alternatives without invented fandom opposition

V4.9 P12 explicitly quotes Jax's conditional explanation and gives a reason to entertain it: his treatment of Gangle. F10 in the preparation register documents the defensive reading, not a widespread literal view. Trial of an unacceptable treatment: “Fans used to believe Jax manipulated Pomni the whole time, but the finale proved them wrong.” Neither the prevalence nor the definitive conclusion is established. Candidate: “Maybe Jax really did lead her on to hurt her. Considering how he's treated Gangle, I can see why you'd believe him. But the finale gives us another conversation to compare it with.” The candidate uses Jax's account and observable behavior, not a fabricated social claim. **Textual judgment: new evidence/alternative controls distinguish these routes.**

### 3. Strong direct evidence and quote-selection regression

R10, E6 18:42.950–18:48.766: Ragatha directly says she tries too hard to get on people's good side and ends up pushing them away. Both scripts omit this specific admission. A compact candidate for the existing P9–10 movement: “Ragatha even tells Kinger what she thinks keeps going wrong. She tries so hard to get on people's good side that she ends up pushing them away.” This treats the self-report as her view, not independently establishes the reactions of her friends. Compare the existing teammate joke and Kinger's advice before choosing where to use it; it could replace repeated explanation, not automatically add duration.

R02, E4 13:56.070–13:58.150: the new quoted question is present in the source. V4.8 P3 ends with the effective verdict “I don't think that makes sober Ragatha a fraud.” V4.9 P3 replaces it with the verified question, without a clear development. Compact candidate: “She even wonders if that was mean to say. But being annoyed with a friend doesn't make every nice thing you've done for them an act.” The original judgment may still be the better economical choice. **Textual judgment: verification is necessary but does not guarantee selection value. Preserve a successful original when the trial adds little.**

### 4. Relational discovery and aftermath

J05, E9 29:05.560–29:10.936 shows Jax telling Kaufmo not to believe anything Ribbit says about him; P14–15 extends the inquiry beyond a private argument. C08, E9 44:25.460–44:56.460 shows Caine's free-will recognition followed by fears of rejection and danger. These are discriminating details, not mere corroborating examples. Candidate Caine continuation: “And the next thing he worries about is that these independent people might hate him. That's the part of free will he finds considerably less appealing.” This is interpretation of his reported fears, not proof the others hate him. **Textual judgment: aftermath test yields specific new material.**

### 5. Qualification continuity

J03, E6 29:39.170–29:44.300: “If I led you on, it was just to make this part hurt you more.” V4.9 P12 retains the conditional, but P16's shorthand “With Pomni, he's the manipulator” can become categorical in isolation. Candidate: “With Ribbit, he says she's been using him. With Pomni, he suggests he may have been using her. Either explanation lets him deny that the friendship mattered.” This preserves the reversal without converting allegations or a conditional account into proof; the prior sharper parallelism has a genuine rhythmic advantage. Test the full local context and visual excerpt. Similarly, Caine's belief the others hate him is not their demonstrated feeling. **Textual judgment: live risk identified; proposed repair untested and not applied to the canonical script.**

### 6. Independent participants and consistency

V4.8 P15 acknowledges Ribbit's suffering and explicitly avoids sole-cause inference. V4.9 P14–15 gives her concrete attempts to resume the friendship and the subsequent discrediting to Kaufmo. V4.9 P17 preserves criticism of Pomni's questioning rather than giving the favored character a blanket exemption. Candidate: “Ribbit's trying to work out what she did wrong. Jax keeps saying nothing happened, then tells Kaufmo not to believe her if she talks about him. How is she supposed to repair that friendship?” The last question is a narrator judgment, not a claim about Ribbit's hidden mental state. No sole-cause inference about abstraction. **Textual judgment: additional perspective produces a specific criticism; physical action in Pomni scene still needs AV review.**

### 7. Creative personality and preservation

The entire roommate/kitchen hypothetical (P5 in both editions) survives exactly after whitespace normalization. Its practical problem produces the judgment about trust. The landlord/deposit analogy survives within changed V4.9 P22; the elaborate sentence is a successful long-construction control. A flattened alternative (“Caine mistakes simulation for genuine freedom”) retains the abstract point but loses the joke. The obedient-friend example in P25 develops an actual contradiction instead of attaching a decorative gag. The same test rejects compulsory first-person or comedic framing in the quiet Queenie passage. **Textual judgment: preserve the concrete experiences, not merely the theme.**

### 8. Narrative placement and callbacks

Move: Pomni's closest-friend affirmation from V4.8 P28 to V4.9 P10. It completes Ragatha's inquiry and supplies context for Jax. Keep delayed: Zooble's optional-adventure proposal V4.9 P20 and feature-request payoff P27; moving them adjacent would lose the accumulated inconvenience and later return. V4.8 P18's full synthesis and V4.9 P19's shorter bridge both orient the comparison; the latter avoids explaining Caine's discovery before its movement. The new rule must choose between these actual functions, not mandate early resolutions or short transitions. **Textual judgment: both early and delayed placement have uses.**

### 9. Duration redistribution and late scope

Actual difference: -12 words with added competing readings, aftermath, independent perspective and comic development. The Gummigoo/brain-scan discussion V4.8 P29 is moved out of spoken scope; it could be the subject of another essay. The quiet closing remains exactly preserved. The central estimate drops about five seconds; all modeled scenarios remain below 20 minutes with two minutes of non-overlapping extras. This does not establish actual edited duration. No new speed target, sentence compression rule or permission to shorten formatting-only work. **Textual and arithmetic judgment: supports allocation by function.**

### 10. Presentation flexibility and speculative provenance

The pasted V4.8 Appendix C reference A opens by stating excitement and a contrast, while reference D opens with an extreme negative verdict and develops it through plot dependencies. Direct verdicts can be the appropriate organizing experience; the V4.9 intake and development clauses explicitly retain them. For the existing Doomsday V6 case described in the pasted Appendix B, the explicit reconstruction frame “This is our prediction, not a confirmed synopsis” and “I favor a combination...” are protected examples of interpretive commentary. A speculative account must not be restructured into a fake mystery, false confirmed synopsis or forbidden provenance disclosure. The underlying Doomsday files are not available here; this is a rule-level control using the embedded case, not a new evidence audit. **Textual review: no intended conflict with existing treatment/provenance rules.**

### 11. Formatting-only protection

The new repair instructions expressly disallow using architectural diagnoses to authorize rewriting during accessibility-only or formatting-only work. Existing Section 7 remains byte-preserved by the merger. Mechanical demonstration on the actual V4.9 reversal excerpt: changing only line breaks keeps normalized text equal, but replacing “he's the manipulator” with “he may have been using her” fails exact comparison. The latter is an editorial candidate, never a layout repair. **Mechanical test: pass on the excerpt. Whole upgraded-engine generation remains untested.**

### 12. Empirical integrity and promise-to-payoff

Appendix A's new comparison labels the two layouts as textual and makes no new claim of fewer restarts. V4.9's three opening questions are addressed: “Not anymore” referent remains unresolved, the Jax literal account is challenged rather than categorically disproved, the red-button evidence distinguishes direct coercion from staging. The title must not promise complete resolution of these ambiguities. A supported partial answer is a legitimate payoff. No claims about actual viewers, voice performance, rights clearance or implemented video. **Textual judgment: explicit promises can be checked without inventing definitive answers.**

## 4. Acceptance status of the prompt upgrade

| Item | Status |
|---|---|
| New governing editorial text | Implemented in patch |
| 02–03/05–08/09/10/11/13 hooks | Implemented in patch |
| New Appendix A/B cases | Implemented in patch |
| Existing structure, hierarchy and safeguards | Protected by design; fixture checked |
| Actual TADC manuscript comparison / selected evidence | Checked |
| Patch operation mechanics | 11/11 fixture and rejection tests passed |
| Standalone merger | Completed against reconstructed V4.8; original-source byte identity unverified |
| Reconstructed baseline vs merged diff | Verified; original-source exact diff unavailable |
| Controlled new prompt executions, human recording, audience study | Not performed |

A fixture pass is not a whole-engine pass. The new text is designed to improve an editorial capability, not to guarantee stronger future outputs. Do not present the change as empirically validated performance improvement. The reconstruction follow-up generated a usable standalone result. An original V4.8 TXT would permit an exact-source comparison. No additional rewrite of the TADC script was requested or performed.

## Integration follow-up — standalone generated

The original V4.8 TXT was not uploaded. The complete V4.8 message is present in the conversation, so the operational sections and later calibration cases were manually reconstructed from that message. Where the earlier V4.3.1 attachment has the retained historical blocks, they were copied directly (publication safeguards, earlier baseline/pacing/reference-guide material and the five full legacy texts). The obsolete V4.3.1 workflow and formatting preferences were not carried forward. The reconstructed baseline is included in the integrated package for comparison. This is not a byte-for-byte extraction of the chat message; transcription differences or omissions cannot be ruled out by the available checks. No original file was overwritten.

- Reconstructed baseline: 320,068 bytes; 48,588 whitespace words; SHA-256 `c2c7286feba948b87d3c3f32ab379b69e9a041bf8d14e94a071a63d543bb23a8`.
- Integrated V4.9: 342,289 bytes; 51,656 whitespace words; SHA-256 `ee52141f01cd700d3d5ce2aab97b16249880ebce67f477a7f91123b826477923`.
- The actual saved integrated file was reopened and independently recomputed by the guarded merger in this session. All 19 operations applied exactly once. Reversal restores the reconstructed input bytes; Sections 4, 7, 9, Appendix C and EXECUTE are unchanged relative to that input.
- All ten numbered sections, thirteen numbered responsibilities, three ordered appendices, five reference start/end pairs and the final activation paragraph are present. The five legacy reference blocks (including Appendix C framing) are byte-equivalent in UTF-8 to the corresponding blocks read from the older attachment; this confirms preservation from that attachment, not exact equality with the unexported V4.8 message.
- Current phrase-aware teleprompter preference retained; the old normal-paragraph-only rule is absent. Historical December 5/13 observations, December 11 cases, Doomsday case and new TADC V4.8–V4.9 case are included. No new presenter or audience data was collected.

The integrated TXT can be used as a standalone engine without the merger or any other companion. It is a reconstructed full-content edition, not an authenticated exact-source preservation edition. If exact preservation against the original V4.8 file is required, compare the included reconstructed baseline against that file, or apply the same guarded merger directly to the original. The historical editorial regression trials below/above were performed in the previous upgrade step and are not independent end-to-end executions of the newly integrated prompt.
