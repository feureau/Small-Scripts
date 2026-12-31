# GPT Prompts — Modular Video Production & SEO Skills

These 9 skills live under `F:\GitHub\Small-Scripts\GPT Prompts\skills\` (grouped by their matching domain folders) alongside the pipeline specifications they govern so any user cloning the repository gets both the specs and the agent skills in one place.

## Included Skills (`9`)

| Skill | Location | Stage / Scope |
| :--- | :--- | :--- |
| `video-essay-pipeline` | `EDLFCPX/video-essay-pipeline/SKILL.md` | Top-level folder organizer & stage router |
| `video-speech-edit` | `EDLFCPX/video-speech-edit/SKILL.md` | Stage 0–2 (`probe`, `transcribe`, take review, `V5` lock gate) |
| `video-motion-graphics` | `EDLFCPX/video-motion-graphics/SKILL.md` | Stage 3A (`V9` trigger-word timing, density, sheet QA) |
| `video-broll-curation` | `EDLFCPX/video-broll-curation/SKILL.md` | Stage 3B (`V1/V2` 100% checkerboard & `V6/A3` inserts, dense sheets) |
| `davinci-resolve-assembly` | `EDLFCPX/davinci-resolve-assembly/SKILL.md` | Stage 4 (DRT template, `A5` ch 11, linked audio, `audit-resolve`) |
| `video-subtitles-and-shorts-edl` | `SEO/video-subtitles-and-shorts-edl/SKILL.md` | Stage 5A (`-top-en`, `-top-zh`, `markerinjector` 3-min Shorts EDL) |
| `video-seo-packaging` | `SEO/video-seo-packaging/SKILL.md` | Stage 5B (YouTube + Shorts `yt.py` JSON & 6 non-YT platforms) |
| `thumbnail-pipeline` | `Thumbnail/thumbnail-pipeline/SKILL.md` | Frame packages, artwork, title tests, cutouts and Shorts covers |
| `commentary-monologue-developer` | `Monologue/commentary-monologue-developer/SKILL.md` | Script drafting, teleprompter formatting, provisional cue lists |

## Discovery & Installation

- **Antigravity (repo workspace open):** Discovered automatically via `.agents/skills.json` at both `Small-Scripts/.agents/skills.json` and `GPT Prompts/.agents/skills.json`.
- **Global install (any workspace / other harnesses):** Run from `GPT Prompts/skills/`:
  ```powershell
  python install_video_pipeline_skills.py                     # Antigravity global (~/.agents/skills)
  python install_video_pipeline_skills.py --harness claude    # Claude Code (~/.claude/skills)
  python install_video_pipeline_skills.py --harness codex     # Codex (~/.codex/skills)
  python install_video_pipeline_skills.py --harness cursor    # Cursor (~/.cursor/skills)
  python install_video_pipeline_skills.py --harness gemini    # Gemini CLI (~/.gemini/skills)
  python install_video_pipeline_skills.py --verify            # Validate frontmatter, bidirectional prompt<->skill links & install
  ```
