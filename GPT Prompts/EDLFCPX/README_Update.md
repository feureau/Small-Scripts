> **Before execution, read the [shared frame-rate contract](OTIO_Frame_Rate_Contract.md).** It overrides fixed rates, template names, TC offsets, equal-span assumptions and frame-based durations below. New edits inherit both timeline R and delivery D independently from the primary A-roll unless explicitly overridden. Probe S per source. Treat legacy creative frame values as 24 fps reference units. Verify actual grading tracks before placement.

Install OTIO_Frame_Rate_Contract.md with all active prompt sets and use the matching engine revision.

# Prompt update — installation and activation
> **Required workflow** — Read the [shared Resolve interchange and speech safeguards](OTIO_Resolve_Interoperability.md) before execution. Select the visual mode and delivery stage at intake. Include this contract when installing the prompts. This takes precedence over conflicting defaults below.


For presenter edits, apply [shared presenter pacing](OTIO_Shared_Speech_Editing_Engine.md#presenter-pacing-from-natural-delivery) before visual timing and after live revisions. Natural cadence overrides all fixed padding and silence budgets below. Measure clean uninterrupted examples from this speaker and session first. Use the shared fallback ranges only where evidence is insufficient. Preserve deliberate holds.

Replace same-name Markdown files in their original prompt directory after backing it up, and put `OTIO_Shared_Speech_Editing_Engine.md` alongside them. The reference showcase is unchanged. External relative links to other prompt collections remain unchanged and require the original directory structure.

Start with talking-head Mode A. The shared spec defines the backend activation gate; do not assume all models are installed or tested. Run smoke tests, establish the baseline, and implement/reuse the persistent CLI helpers before switching production ASR. The adaptive speech pass and downstream word anchors use the same contract. Existing visual policies, specialized Resolve track layouts and output conventions are intentionally preserved. This is a prompt/specification update, not a working Python application or tested Resolve exporter.

Mixed-rate rules supersede old equal-frame assumptions. Legacy numerical speech thresholds remain review indicators and pacing targets, not permission to discard intentional speech. Existing editorial visual quotas have not been changed.
