---
name: video-seo-packaging
description: >-
  Develops, reviews, scores and retests YouTube titles. Generates and validates YouTube long-form and Shorts yt.py JSON sidecars plus
  multi-platform social copy (Bilibili, Bluesky, Instagram, Patreon, TikTok,
  Tumblr). Use when generating SEO metadata for full renders or Shorts folders.
---

# Multi-Platform SEO Packaging (Stage 5B)

Resolve prompt links from the live checkout at F:\GitHub\Small-Scripts\GPT Prompts\skills\SEO\video-seo-packaging. Read [shared packaging](../../../SEO/YouTube_Packaging_Common.md) first. For YouTube title work read [development](../../../SEO/YouTube_Title_Development.md), [channel strategy](../../../SEO/YouTube_Channel_Strategy.md), [evaluation](../../../SEO/YouTube_Title_Evaluation.md) and the relevant long or Short prompt linked below. For titles, reviews, scoring or retest proposals alone stop after that action. Preserve approved titles. Do not create release files or launch tests for those requests.

For full metadata work read [SEO_Complete_Set_Pipeline.md](../../../SEO/SEO_Complete_Set_Pipeline.md), [YouTube_Packaging_Common.md](../../../SEO/YouTube_Packaging_Common.md), and each target platform `.md` file ([SEO_yt_Long.md](../../../SEO/SEO_yt_Long.md), [SEO_yt_Short.md](../../../SEO/SEO_yt_Short.md), [SEO_yt_JSON.md](../../../SEO/SEO_yt_JSON.md), [SEO_BiliBili.md](../../../SEO/SEO_BiliBili.md), [SEO_Bsky.md](../../../SEO/SEO_Bsky.md), [SEO_Instagram.md](../../../SEO/SEO_Instagram.md), [SEO_Patreon.md](../../../SEO/SEO_Patreon.md), [SEO_Tiktok.md](../../../SEO/SEO_Tiktok.md), [SEO_Tumblr.md](../../../SEO/SEO_Tumblr.md)) before writing copy.

The following file defaults apply only to requested release deliverables.

## 1. YouTube Long-Form & `yt.py` JSON Guardrails
- Save `<base>-youtube.txt`, `<base>-youtube.json`, `<base>-youtube-packaging.md`, and the 6 non-YouTube platform `.txt` files directly beside the rendered video in `06_Renders/` by default (so `yt.py` auto-discovers sidecars), reserving `07_SEO/Thumbnails/` for thumbnails unless `07_SEO/` is explicitly requested.
- Exact 4-key JSON schema: `{"title": str, "description": str, "hashtags": list[str], "tags": list[str]}`.
- **Tags:** Max `15` unique tags, each strictly matching `^[A-Za-z0-9 ]{1,30}$` (ASCII letters/numbers/spaces only — **no hyphens, punctuation, or outer whitespace**).
- Move terminal hashtags into `"hashtags"` only (never duplicate them at the end of `"description"`).

## 2. Chapter-Split Shorts Folders (`1080p/HDR/en`, `1080p/SDR/en`, `1920p/HDR/en`)
- Use Windows `\\?\...` extended-length paths in Python scripts whenever full paths approach `260` characters.
- Enumerate exact rendered filenames and **skip standalone `*_Outro_*` sign-off clips and full-length vertical renders**.
- **HDR Shorts (`HDR/en`):** Save `<exact_render_stem>-youtube.json` beside each Short.
- **SDR Shorts (`SDR/en`):** Save `<shorts_dir>/tiktok/<exact_render_stem>-tiktok.txt` and `<shorts_dir>/instagram/<exact_render_stem>-instagram.txt`.

## 3. Cross-Platform Firewall & Validation
- **Zero `"YouTube"` Mentions:** Grep all non-YouTube files (`-bilibili.txt`, `-bsky.txt`, `-instagram.txt`, `-patreon.txt`, `-tiktok.txt`, `-tumblr.txt` + Shorts social folders) and verify `0` occurrences of `"youtube"` (case-insensitive).
- **Bluesky (`-bsky.txt`):** Verify every post is `<= 300` characters.
- Run [seo_tools.py](../../../../Programming/seo_tools.py) `validate "<video_path>"` when `_words.json` is present alongside the render.
