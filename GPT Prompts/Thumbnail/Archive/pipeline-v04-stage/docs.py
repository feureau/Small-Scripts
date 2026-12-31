from pathlib import Path
def change(file,edits):
    path=Path(file)
    s=path.read_text(encoding='utf8')
    for a,b in edits:
        assert a in s,a
        s=s.replace(a,b)
    path.write_text(s,encoding='utf8')
change('SKILL.md',[('Produce or revise','Plan, produce or revise'),('Read both guides before production.', '''Read both guides and their 0.4 modules for the requested stage. Use the live channel preferences and history. For title work read the shared packaging and long-form title guides. Develop the audience brief and title shortlist before frame scouting. Prefer one-sentence titles. Honor locked choices and explicit counts. Standard production uses three pairs, with six reserved for explicit creative exploration. Continue through production without a new approval pause when already requested. For titles only give the shortlist. Record explicit rejections and import supplied reports through the runner. Use the default sequential PowerShell backend and resume interrupted frame jobs. Run validate after publishing.''')])
change('Thumbnail_Pipeline.md',[('Version 0.3','Version 0.4'),('## Working agreement','''## Workflow modules

1. Read [channel memory](Thumbnail_Channel_Memory.md) and [experiment review](Thumbnail_Experiment_Review.md). Check prior results and rejected ideas.
2. Complete the [audience brief](Thumbnail_Creative_Brief.md) and [title development](Thumbnail_Title_Development.md) before selecting frames.
3. Apply [visual direction](Thumbnail_Visual_Direction.md) and [technical QA](Thumbnail_Technical_QA.md) for production. Keep explicit choices and scope.

## Working agreement'''),('With no requested count, develop three title hypotheses and use','Default to three distinct packages with one visual per title. Only for an explicit open creative exploration use'),('Run python -B test_thumbnail_pipeline.py after changes.', 'Run python -B -m unittest discover -p "test_thumbnail*.py" after changes.')])
change('Thumbnail_Guided_Run.md',[('production · 0.3','production · 0.4'),('## 2. Choose','''Follow the [channel memory](Thumbnail_Channel_Memory.md) and [experiment](Thumbnail_Experiment_Review.md) procedures for supplied evidence. Use the [creative brief](Thumbnail_Creative_Brief.md) and [title workflow](Thumbnail_Title_Development.md) for three fresh packages. Skip title development for approved titles. Select a [visual treatment](Thumbnail_Visual_Direction.md) per package and follow [technical QA](Thumbnail_Technical_QA.md).

## 2. Choose'''),('For a typical three-challenger plus leading-title request','Only for an explicit three-challenger plus leading-title request')])
change('Thumbnail_Pipeline_Changes.md',[('## 0.3','''## 0.4 — Title development, channel memory and restartable scouting

- Standard batches use three distinct packages. Explicit exploration retains six.
- Separate editorial decisions, channel preferences, rejected titles and observed experiments.
- Add sequential PowerShell extraction, cached frames, resume, diagnostics, font checks, comparison and validation. Existing layouts and published records remain readable.

## 0.3''')])

