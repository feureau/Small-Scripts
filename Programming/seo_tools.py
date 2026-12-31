#!/usr/bin/env python3
"""seo_tools.py - deterministic helpers for the SEO transcription / subtitle / YouTube pipeline.

Moves the mechanical parts of the GPT Prompts/SEO pipeline out of prose and into code so every
run applies identical checks, and the LLM only handles judgement calls.

Subcommands (all accept the rendered video path; sibling paths are resolved automatically):

  audio     Fast audio-track audit: identity hash of the first 60 s per stream + sampled loudness
            windows -> recommended `transcribe.py -t N` and whether `--normalize-peak` is needed.
  stale     Compare the render fingerprint (size / mtime / duration) with the words JSON, SRT and
            SEO files -> which stages must be (re)run.
  stamp     Write the current render fingerprint into the words JSON and the packaging brief.
  repair    Script-anchored transcript repair from <base>_words_raw.json:
              * number / contraction normalisation before diffing (removes spelled-number noise)
              * auto-fix proper nouns, compounds and diacritics against a lexicon from the script
              * classify every remaining difference: ignore / review / ALERT (negation, number,
                date, name swap) / info (cut sections, unscripted ad-libs)
              * optional targeted second opinion: re-decode only flagged spans with Whisper
                large-v3 (+ lexicon prompt) and resolve ASR-error vs genuine spoken slip
              * optional overrides JSON for LLM / human decisions
              * fixes words first, then rebuilds <base>.srt + <base>-en.srt + <base>_words.json
                from the same corrected words (single source of truth, cue timings locked)
  chapters  Candidate YouTube chapter starts from script paragraph breaks aligned to word timings.
  validate  Hard-constraint validation: words JSON, SRT lock, YouTube TXT<->JSON round trip,
            byte / tag / chapter limits, yt.py tag compatibility, numeric claim cross-check.

Examples:
  python seo_tools.py audio   "06_Renders/<base>.mkv"
  python seo_tools.py stale   "06_Renders/<base>.mkv"
  python seo_tools.py repair  "06_Renders/<base>.mkv" --second-opinion
  python seo_tools.py repair  "06_Renders/<base>.mkv" --overrides "03_Transcripts/<base>_overrides.json"
  python seo_tools.py chapters "06_Renders/<base>.mkv" --min-gap 25
  python seo_tools.py validate "06_Renders/<base>.mkv"
"""
from __future__ import annotations

import argparse
import difflib
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

VIDEO_EXTS = (".mkv", ".mp4", ".mov", ".m4v", ".webm")
LANG_SUFFIX_RE = re.compile(r"-(en|zh|id|cn|ja|ko|es|fr|de)$", re.I)
FINGERPRINT_COMMENT_RE = re.compile(r"<!--\s*render_fingerprint:\s*(\{.*?\})\s*-->", re.S)

try:  # Windows consoles default to cp1252; keep emoji / diacritics printable.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ----------------------------------------------------------------------------------------------
# Path resolution & fingerprints
# ----------------------------------------------------------------------------------------------
@dataclass
class Paths:
    video: Path | None
    base: str
    sub_base: str
    out_dir: Path
    proj_dir: Path
    json_dir: Path
    seo_dir: Path
    docs_dir: Path | None

    @property
    def srt(self) -> Path: return self.out_dir / f"{self.sub_base}.srt"
    @property
    def srt_en(self) -> Path: return self.out_dir / f"{self.sub_base}-en.srt"
    @property
    def words_raw(self) -> Path: return self.json_dir / f"{self.base}_words_raw.json"
    @property
    def words(self) -> Path: return self.json_dir / f"{self.base}_words.json"
    @property
    def report_md(self) -> Path: return self.json_dir / f"{self.base}_repair_report.md"
    @property
    def report_json(self) -> Path: return self.json_dir / f"{self.base}_repair_report.json"
    @property
    def overrides(self) -> Path: return self.json_dir / f"{self.base}_overrides.json"
    @property
    def chapters_md(self) -> Path: return self.json_dir / f"{self.base}_chapters.md"
    @property
    def yt_txt(self) -> Path: return self.seo_dir / f"{self.base}-youtube.txt"
    @property
    def yt_json(self) -> Path: return self.seo_dir / f"{self.base}-youtube.json"
    @property
    def packaging(self) -> Path: return self.seo_dir / f"{self.base}-youtube-packaging.md"


def _strip_horz_vert(stem: str, folder: Path) -> str:
    m = re.search(r"(?i)[\s_-]*\b(horz|vert)\b", stem)
    if not m:
        return stem
    other = "vert" if m.group(1).lower() == "horz" else "horz"
    twin = stem[: m.start(1)] + (other.upper() if m.group(1).isupper() else other.capitalize()) + stem[m.end(1):]
    if any((folder / f"{twin}{ext}").exists() for ext in VIDEO_EXTS) or any(
        p.stem.lower() == twin.lower() for p in folder.glob("*") if p.suffix.lower() in VIDEO_EXTS
    ):
        return (stem[: m.start()] + stem[m.end():]).strip()
    return stem


def resolve_paths(target: str) -> Paths:
    p = Path(target).expanduser().resolve()
    video = None
    if p.is_dir():
        cands = [c for c in p.iterdir() if c.suffix.lower() in VIDEO_EXTS]
        if not cands and (p / "06_Renders").is_dir():
            cands = [c for c in (p / "06_Renders").iterdir() if c.suffix.lower() in VIDEO_EXTS]
        tops = [c for c in cands if c.stem.lower().endswith("-top")]
        cands = tops or cands
        if len(cands) != 1:
            raise SystemExit(f"Could not pick one render in {p}: {[c.name for c in cands]} (pass the file).")
        video = cands[0]
    elif p.suffix.lower() in VIDEO_EXTS:
        video = p
    elif p.suffix.lower() == ".srt":
        stem = LANG_SUFFIX_RE.sub("", p.stem)
        for ext in VIDEO_EXTS:
            if (p.parent / f"{stem}{ext}").exists():
                video = p.parent / f"{stem}{ext}"
                break
        if video is None:
            out_dir = p.parent
            proj = out_dir.parent if out_dir.name.lower() in ("06_renders", "output", "o", "v") else out_dir
            json_dir = proj / "03_Transcripts" if (proj / "03_Transcripts").is_dir() else out_dir
            seo_dir = proj / "07_SEO" if (proj / "07_SEO").is_dir() or (proj / "06_Renders").is_dir() else out_dir
            docs = proj / "01_Docs" if (proj / "01_Docs").is_dir() else None
            return Paths(None, stem, stem, out_dir, proj, json_dir, seo_dir, docs)
    else:
        raise SystemExit(f"Unsupported target: {p}")
    out_dir = video.parent
    proj = out_dir.parent if out_dir.name.lower() in ("06_renders", "output", "o", "v") else out_dir
    json_dir = proj / "03_Transcripts" if (proj / "03_Transcripts").is_dir() else out_dir
    numbered = (proj / "06_Renders").is_dir() or (proj / "01_Docs").is_dir()
    seo_dir = proj / "07_SEO" if numbered else out_dir
    docs = proj / "01_Docs" if (proj / "01_Docs").is_dir() else None
    base = video.stem
    return Paths(video, base, _strip_horz_vert(base, out_dir), out_dir, proj, json_dir, seo_dir, docs)


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def ffprobe(path: Path) -> dict:
    r = run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    if r.returncode != 0:
        raise SystemExit(f"ffprobe failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def render_fingerprint(video: Path) -> dict:
    st = video.stat()
    dur = None
    try:
        dur = round(float(ffprobe(video)["format"]["duration"]), 3)
    except Exception:
        pass
    return {
        "file": video.name,
        "size": st.st_size,
        "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
        "duration": dur,
    }


def fingerprints_match(a: dict | None, b: dict | None) -> bool:
    if not a or not b:
        return False
    return a.get("size") == b.get("size") and a.get("mtime") == b.get("mtime")


# ----------------------------------------------------------------------------------------------
# SRT helpers
# ----------------------------------------------------------------------------------------------
TC_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")


def tc_to_s(h, m, s, ms) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def s_to_tc(t: float) -> str:
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_srt(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    cues = []
    for block in re.split(r"\r?\n\s*\r?\n", text.strip()):
        lines = [l for l in block.splitlines() if l.strip()]
        if len(lines) < 2:
            continue
        m = TC_RE.search(lines[1])
        if not m:
            continue
        cues.append({
            "index": int(lines[0].strip()) if lines[0].strip().isdigit() else None,
            "start": tc_to_s(*m.groups()[:4]),
            "end": tc_to_s(*m.groups()[4:]),
            "tc": lines[1].strip(),
            "text": " ".join(l.strip() for l in lines[2:]),
        })
    return cues


def write_srt(path: Path, cues: list[dict]) -> None:
    out = []
    for i, c in enumerate(cues, 1):
        out.append(f"{i}\n{s_to_tc(c['start'])} --> {s_to_tc(c['end'])}\n{c['text']}")
    path.write_text("\n\n".join(out) + "\n", encoding="utf-8", newline="\n")


# ----------------------------------------------------------------------------------------------
# Text normalisation (numbers, contractions, accents)
# ----------------------------------------------------------------------------------------------
ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ORD_IRREG = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth",
             "nine": "ninth", "twelve": "twelfth"}
NUMBER_WORDS = set(ONES) | set(TENS[2:]) | {"hundred", "thousand", "million", "billion", "point",
                                            "percent", "dollars", "dollar", "half", "quarter"}
NUMBER_WORDS |= {ORD_IRREG.get(w, (w[:-1] + "ieth") if w.endswith("y") else w + "th")
                 for w in list(ONES[1:]) + TENS[2:]}
NUMBER_WORDS |= {"hundredth", "thousandth"}
NEGATIONS = {"not", "no", "never", "nothing", "none", "nobody", "neither", "nor", "without", "cannot"}
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday",
          "saturday", "sunday"}
STOPWORDS = set("""a an the and or but so to of in on at for from by with as is are was were be been being
it its it's this that these those there their they them he she his her him we our us you your i me my
do does did have has had will would can could should shall may might must just also then than very
up out over into onto about like well oh um uh yeah okay right now""".split())
PRONOUN_IS = {"it", "that", "he", "she", "there", "what", "here", "who", "where", "how", "this", "let"}


def int_words(n: int) -> list[str]:
    if n < 20:
        return [ONES[n]]
    if n < 100:
        t, o = divmod(n, 10)
        return [TENS[t]] + ([ONES[o]] if o else [])
    if n < 1000:
        h, r = divmod(n, 100)
        return [ONES[h], "hundred"] + (int_words(r) if r else [])
    for div, name in ((10**9, "billion"), (10**6, "million"), (1000, "thousand")):
        if n >= div:
            q, r = divmod(n, div)
            return int_words(q) + [name] + (int_words(r) if r else [])
    return [str(n)]


def year_words(n: int) -> list[str]:
    if 2000 <= n <= 2009:
        return ["two", "thousand"] + ([ONES[n - 2000]] if n > 2000 else [])
    hi, lo = divmod(n, 100)
    if lo == 0:
        return int_words(hi) + ["hundred"]
    return int_words(hi) + (["oh", ONES[lo]] if lo < 10 else int_words(lo))


def ordinalise(words: list[str]) -> list[str]:
    last = words[-1]
    if last in ORD_IRREG:
        last = ORD_IRREG[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last = last + "th"
    return words[:-1] + [last]


def number_token_words(tok: str) -> list[str] | None:
    """Spell a digit-bearing token (54.8%, $63, 15th, 1,000, 0.53, 1948) as words; None if not numeric."""
    t = tok.replace(",", "")
    m = re.fullmatch(r"(\$)?(\d+)(?:\.(\d+))?(st|nd|rd|th|s)?(%)?", t, re.I)
    if not m:
        return None
    dollar, ip, dp, suf, pct = m.groups()
    n = int(ip)
    if dp is None and not dollar and not pct and not suf and 1100 <= n <= 2099 and len(ip) == 4:
        words = year_words(n)
    else:
        words = int_words(n) if len(ip) < 13 else list(ip)
    if dp:
        words = words + ["point"] + [ONES[int(d)] for d in dp]
    if suf and suf.lower() in ("st", "nd", "rd", "th"):
        words = ordinalise(words)
    if pct:
        words.append("percent")
    if dollar:
        words.append("dollars")
    return words


def deaccent(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def letters(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", deaccent(s).lower())


def expand_contraction(w: str) -> list[str]:
    lw = w.lower().replace("\u2019", "'")
    special = {"can't": ["can", "not"], "won't": ["will", "not"], "shan't": ["shall", "not"],
               "cannot": ["can", "not"], "let's": ["let", "us"], "ain't": ["is", "not"]}
    if lw in special:
        return special[lw]
    for suf, rep in (("n't", "not"), ("'d", "would"), ("'ll", "will"), ("'re", "are"), ("'ve", "have"), ("'m", "am")):
        if lw.endswith(suf) and len(lw) > len(suf):
            return [lw[: -len(suf)], rep]
    if lw.endswith("'s") and lw[:-2] in PRONOUN_IS:
        return [lw[:-2], "is"]
    return [lw]


def norm_subtokens(surface: str) -> list[str]:
    """Normalised comparison subtokens for one surface token (may be several or zero)."""
    out: list[str] = []
    for piece in re.split(r"[-\u2010-\u2015/]+", surface):
        core = piece.strip(".,;:!?\"'()[]{}\u201c\u201d\u2018\u2019\u2026*")
        if not core:
            continue
        nw = number_token_words(core)
        if nw is not None:
            out.extend(nw)
            continue
        for e in expand_contraction(core):
            l = letters(e)
            if l:
                out.append(l)
    return out


def tokenize_script(text: str) -> tuple[list[str], list[int]]:
    """Return (surface tokens, paragraph index per token). Paragraphs = blank-line separated blocks."""
    toks, paras = [], []
    for pi, block in enumerate(re.split(r"\n\s*\n", text.replace("\r\n", "\n"))):
        for t in block.split():
            toks.append(t)
            paras.append(pi)
    return toks, paras


@dataclass
class SubSeq:
    subs: list[str] = field(default_factory=list)
    owner: list[int] = field(default_factory=list)  # subtoken -> surface token index
    first: list[int] = field(default_factory=list)  # surface token -> first subtoken index (or next)


def build_subseq(tokens: list[str], drop_number_and: bool = True) -> SubSeq:
    ss = SubSeq()
    for ti, t in enumerate(tokens):
        ss.first.append(len(ss.subs))
        for s in norm_subtokens(t):
            ss.subs.append(s)
            ss.owner.append(ti)
    if drop_number_and:  # "two hundred and fifty" -> "two hundred fifty"
        keep = []
        for i, s in enumerate(ss.subs):
            if s == "and" and 0 < i < len(ss.subs) - 1 and ss.subs[i - 1] in ("hundred", "thousand", "million") \
                    and ss.subs[i + 1] in NUMBER_WORDS:
                continue
            keep.append(i)
        ss.subs = [ss.subs[i] for i in keep]
        ss.owner = [ss.owner[i] for i in keep]
        ss.first = []
        j = 0
        for ti in range(len(tokens)):
            while j < len(ss.owner) and ss.owner[j] < ti:
                j += 1
            ss.first.append(j)
    return ss


def is_sentence_end(tok: str) -> bool:
    return bool(re.search(r"[.!?:\u2026][\"'\u201d\u2019)]*$", tok))


def build_lexicon(script_tokens: list[str], extra_text: str = "", extra_terms: list[str] | None = None) -> set[str]:
    """Proper-noun lexicon (letters() keys) from mid-sentence capitals, diacritics, internal caps/dots."""
    lex: set[str] = set()

    def consider(toks: list[str]):
        prev = "."
        for t in toks:
            core = t.strip(".,;:!?\"'()[]{}\u201c\u201d\u2018\u2019*")
            core = re.sub(r"['\u2019]s$", "", core)
            if not core:
                prev = t
                continue
            for piece in re.split(r"[-\u2010-\u2015/]+", core):
                if not piece or piece == "I" or piece.isdigit():
                    continue
                special = (deaccent(piece) != piece) or re.search(r"[a-z][A-Z]|[A-Z]\.[A-Z]", piece)
                if special or (piece[0].isupper() and not is_sentence_end(prev) and not piece.isupper()):
                    lex.add(letters(piece))
            prev = t

    consider(script_tokens)
    if extra_text:
        consider(extra_text.split())
    for term in extra_terms or []:
        for piece in re.split(r"[\s-]+", term):
            if letters(piece):
                lex.add(letters(piece))
    common = {"i", "a", "the", "but", "and", "so", "if", "then", "now", "even", "season", "december",
              "november", "october", "january", "february", "march", "april", "june", "july", "august",
              "september", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
    return {w for w in lex if w and w not in common and not w.isdigit()}


def lexicon_surface_map(script_tokens: list[str]) -> dict[str, str]:
    """letters-key -> preferred script surface for single-piece proper nouns."""
    m: dict[str, str] = {}
    for t in script_tokens:
        core = t.strip(".,;:!?\"'()[]{}\u201c\u201d\u2018\u2019*")
        core = re.sub(r"['\u2019]s$", "", core)
        if core:
            m.setdefault(letters(core), core)
    return m


def ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def split_punct(tok: str) -> tuple[str, str, str]:
    m = re.match(r"^([\"'\u201c\u2018(\[]*)(.*?)([\"'\u201d\u2019)\].,;:!?\u2026]*)$", tok)
    return (m.group(1), m.group(2), m.group(3)) if m else ("", tok, "")


def transfer_surface(new_core: str, old_tokens: list[str]) -> str:
    """Script spelling for the core, ASR punctuation/capitalisation context kept."""
    lead = split_punct(old_tokens[0])[0] if old_tokens else ""
    trail = split_punct(old_tokens[-1])[2] if old_tokens else ""
    core = split_punct(new_core)[1]
    if old_tokens:
        old_core = split_punct(old_tokens[0])[1]
        if old_core[:1].isupper() and core[:1].islower():
            core = core[:1].upper() + core[1:]
    # keep possessive 's spoken by ASR ("Xion's" -> "Shion's")
    old_last_core = split_punct(old_tokens[-1])[1] if old_tokens else ""
    if re.search(r"['\u2019]s$", old_last_core) and not re.search(r"['\u2019]s$", core):
        core += "'s"
    return f"{lead}{core}{trail}"


# ----------------------------------------------------------------------------------------------
# Alignment (ASR words <-> script) shared by repair & chapters
# ----------------------------------------------------------------------------------------------
@dataclass
class Alignment:
    asr: SubSeq
    scr: SubSeq
    opcodes: list
    asr_to_scr_tok: dict  # asr token idx -> script token idx (from equal blocks)


def align(asr_tokens: list[str], script_tokens: list[str]) -> Alignment:
    a = build_subseq(asr_tokens)
    s = build_subseq(script_tokens)
    sm = difflib.SequenceMatcher(None, a.subs, s.subs, autojunk=False)
    ops = sm.get_opcodes()
    a2s = {}
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            for k in range(i2 - i1):
                a2s.setdefault(a.owner[i1 + k], s.owner[j1 + k])
    return Alignment(a, s, ops, a2s)


def token_range(ss: SubSeq, i1: int, i2: int, n_tokens: int) -> tuple[int, int]:
    if i1 < i2:
        return ss.owner[i1], ss.owner[i2 - 1] + 1
    pos = ss.owner[i1] if i1 < len(ss.owner) else n_tokens
    return pos, pos


# ----------------------------------------------------------------------------------------------
# audio
# ----------------------------------------------------------------------------------------------
def cmd_audio(args) -> int:
    P = resolve_paths(args.target)
    info = ffprobe(P.video)
    dur = float(info["format"]["duration"])
    streams = [s for s in info["streams"] if s.get("codec_type") == "audio"]
    if not streams:
        print("No audio streams.")
        return 1
    n_win = max(3, args.windows)
    win = min(args.window_len, dur / n_win)
    starts = [max(0.0, (dur - win) * (k + 0.5) / n_win) for k in range(n_win)]
    rows = []
    for ai, st in enumerate(streams):
        h = run(["ffmpeg", "-v", "error", "-t", "60", "-i", str(P.video), "-map", f"0:a:{ai}", "-ac", "1",
                 "-ar", "16000", "-f", "md5", "-"]).stdout.strip()
        means, maxes = [], []
        for t0 in starts:
            r = run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{t0:.2f}", "-t", f"{win:.2f}", "-i", str(P.video),
                     "-map", f"0:a:{ai}", "-vn", "-af", "volumedetect", "-f", "null", "-"])
            mm = re.search(r"mean_volume:\s*(-?[\d.]+|-inf)", r.stderr)
            mx = re.search(r"max_volume:\s*(-?[\d.]+|-inf)", r.stderr)
            if mm:
                means.append(-120.0 if "inf" in mm.group(1) else float(mm.group(1)))
            if mx:
                maxes.append(-120.0 if "inf" in mx.group(1) else float(mx.group(1)))
        title = (st.get("tags") or {}).get("title", "")
        rows.append({
            "track": ai + 1, "codec": st.get("codec_name"), "channels": st.get("channels"),
            "layout": st.get("channel_layout"), "title": title, "md5_60s": h,
            "mean_db": round(sum(means) / len(means), 1) if means else None,
            "max_db": round(max(maxes), 1) if maxes else None,
        })
    # recommendation
    voice = [r for r in rows if re.search(r"voice|dialog|mic|vo\b|narrat", r["title"] or "", re.I)]
    usable = [r for r in rows if r["mean_db"] is not None and r["mean_db"] > -60]
    pool = voice or [r for r in usable if (r["channels"] or 2) <= 2] or usable or rows
    best = max(pool, key=lambda r: (r["mean_db"] or -999))
    identical = len({r["md5_60s"] for r in rows}) == 1
    if identical:
        best = rows[0]
    need_norm = best["max_db"] is not None and best["max_db"] < -6.0
    print(f"Render: {P.video.name}  ({dur:.3f}s, sampled {n_win} x {win:.1f}s windows)")
    for r in rows:
        print(f"  track {r['track']}: {r['codec']} {r['channels']}ch {r['layout'] or ''} "
              f"mean {r['mean_db']} dB, max {r['max_db']} dB, md5(60s) {r['md5_60s'][-8:]} {('[' + r['title'] + ']') if r['title'] else ''}")
    print(f"Identical first-60s audio across tracks: {identical}")
    print(f"RECOMMEND: -t {best['track']}" + ("  --normalize-peak -3.0" if need_norm else "  (no --normalize-peak needed)"))
    if args.json:
        print(json.dumps({"tracks": rows, "recommended_track": best["track"], "normalize_peak": need_norm}, indent=2))
    return 0


# ----------------------------------------------------------------------------------------------
# stale / stamp
# ----------------------------------------------------------------------------------------------
def read_brief_fingerprint(path: Path) -> dict | None:
    if not path.exists():
        return None
    m = FINGERPRINT_COMMENT_RE.search(path.read_text(encoding="utf-8", errors="replace"))
    return json.loads(m.group(1)) if m else None


def cmd_stale(args) -> int:
    P = resolve_paths(args.target)
    fp = render_fingerprint(P.video)
    vid_mtime = P.video.stat().st_mtime
    status = {}

    def judge_words(path: Path) -> str:
        if not path.exists():
            return "MISSING"
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return "UNREADABLE"
        if not d.get("aligned_with_whisperx"):
            return "STALE (not WhisperX-aligned)"
        jf = d.get("source_fingerprint")
        if jf:
            return "OK" if fingerprints_match(jf, fp) else f"STALE (fingerprint {jf.get('mtime')} != render {fp['mtime']})"
        last_end = max((w.get("end", 0) for w in d.get("words", [])), default=0)
        if fp["duration"] and last_end > fp["duration"] + 1.0:
            return f"STALE (last word {last_end:.1f}s > render {fp['duration']:.1f}s)"
        if path.stat().st_mtime < vid_mtime:
            return "STALE (older than render, no fingerprint)"
        return "PROBABLY OK (no fingerprint; run `stamp`)"

    status["words_raw.json"] = judge_words(P.words_raw)
    status["words.json"] = judge_words(P.words)
    for label, path in (("srt", P.srt), ("srt-en", P.srt_en)):
        if not path.exists():
            status[label] = "MISSING"
        elif path.stat().st_mtime < vid_mtime:
            status[label] = "STALE (older than render)"
        else:
            cues = parse_srt(path)
            if cues and fp["duration"] and cues[-1]["end"] > fp["duration"] + 0.5:
                status[label] = "STALE (cues beyond render end)"
            else:
                status[label] = "OK"
    bfp = read_brief_fingerprint(P.packaging)
    for label, path in (("youtube.txt", P.yt_txt), ("youtube.json", P.yt_json), ("packaging.md", P.packaging)):
        if not path.exists():
            status[label] = "MISSING"
        elif bfp is not None:
            status[label] = "OK" if fingerprints_match(bfp, fp) else f"STALE (brief fingerprint {bfp.get('mtime')} != render {fp['mtime']})"
        elif path.stat().st_mtime < vid_mtime:
            status[label] = "STALE (older than render)"
        else:
            status[label] = "PROBABLY OK (no fingerprint)"
    for lang in ("zh", "id"):
        p = P.out_dir / f"{P.sub_base}-{lang}.srt"
        if p.exists():
            status[f"srt-{lang}"] = "STALE (older than render)" if p.stat().st_mtime < vid_mtime else "OK"
    print(f"Render: {P.video.name}  size={fp['size']}  mtime={fp['mtime']}  duration={fp['duration']}")
    for k, v in status.items():
        print(f"  {k:14} {v}")
    need = []
    if not status["words.json"].startswith("OK") and not status["words_raw.json"].startswith("OK"):
        need.append("transcribe (Phase 1A)")
    if any(not status[k].startswith("OK") for k in ("words.json", "srt", "srt-en")):
        need.append("repair (Phase 1B)")
    if any(not status[k].startswith(("OK", "PROBABLY")) for k in ("youtube.txt", "youtube.json")):
        need.append("YouTube SEO (Phase 3)")
    print("RERUN: " + (", ".join(need) if need else "nothing - all deliverables match this render"))
    if args.json:
        print(json.dumps({"fingerprint": fp, "status": status, "rerun": need}, indent=2))
    return 0


def stamp_brief(path: Path, fp: dict) -> bool:
    if not path.exists():
        return False
    txt = path.read_text(encoding="utf-8")
    comment = f"<!-- render_fingerprint: {json.dumps(fp, ensure_ascii=False)} -->"
    txt = FINGERPRINT_COMMENT_RE.sub(comment, txt) if FINGERPRINT_COMMENT_RE.search(txt) else txt.rstrip() + "\n\n" + comment + "\n"
    path.write_text(txt, encoding="utf-8")
    return True


def cmd_stamp(args) -> int:
    P = resolve_paths(args.target)
    fp = render_fingerprint(P.video)
    for path in (P.words_raw, P.words):
        if path.exists():
            d = json.loads(path.read_text(encoding="utf-8"))
            d["source_fingerprint"] = fp
            if not d.get("duration"):
                d["duration"] = fp["duration"]
            path.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Stamped {path.name}")
    if not args.words_only and stamp_brief(P.packaging, fp):
        print(f"Stamped {P.packaging.name}")
    print(json.dumps(fp))
    return 0


# ----------------------------------------------------------------------------------------------
# repair
# ----------------------------------------------------------------------------------------------
@dataclass
class Hunk:
    a1: int
    a2: int
    s1: int
    s2: int
    cls: str = ""          # autofix | ignore | review | alert | info
    kind: str = ""
    score: float = 1.0
    replacement: list[str] | None = None  # new surface tokens for a1:a2 when applied
    second: str = ""       # script | asr | inconclusive | ""
    heard: str = ""
    note: str = ""


def script_rep(s_toks: list[str], a_toks: list[str]) -> list[str]:
    """Script surface tokens carrying the ASR span's capitalisation, punctuation and possessive."""
    if not s_toks:
        return []
    rep = [split_punct(t)[1] for t in s_toks]
    rep = [r for r in rep if r] or [split_punct(s_toks[-1])[1]]
    if a_toks:
        rep[-1] = transfer_surface(rep[-1], [a_toks[-1]])
        first_core = split_punct(a_toks[0])[1]
        if first_core[:1].isupper() and rep[0][:1].islower():
            rep[0] = rep[0][:1].upper() + rep[0][1:]
        elif first_core[:1].islower() and rep[0][:1].isupper() and letters(rep[0]) in STOPWORDS:
            rep[0] = rep[0][:1].lower() + rep[0][1:]
    return rep


def pick_script_by_overlap(P: Paths, asr_tokens: list[str], explicit: str | None) -> tuple[Path | None, list[tuple[str, float]]]:
    if explicit:
        return Path(explicit), []
    roots = [d for d in (P.docs_dir, P.proj_dir) if d]
    cands = set()
    for r in roots:
        for pat in ("*teleprompter*.txt", "*monologue*.txt", "*essay*.txt", "*script*.txt", "*monologue*.md", "*script*.md"):
            cands |= {Path(c) for c in glob.glob(str(r / pat))}
    if not cands:
        return None, []
    asr_set = build_subseq(asr_tokens).subs
    scores = []
    for c in cands:
        toks, _ = tokenize_script(c.read_text(encoding="utf-8", errors="replace"))
        s = build_subseq(toks).subs
        sm = difflib.SequenceMatcher(None, asr_set, s, autojunk=False)
        matched = sum(b.size for b in sm.get_matching_blocks())
        scores.append((c, matched / max(1, len(asr_set))))
    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[0][0], [(c.name, round(v, 3)) for c, v in scores]


class SecondOpinion:
    def __init__(self, video: Path, track: int, lexicon_terms: list[str], model: str, language: str):
        import numpy as np
        from faster_whisper import WhisperModel
        self.np = np
        print(f"   [second-opinion] loading audio (track {track}) ...")
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", f"0:a:{track - 1}", "-ac", "1",
                            "-ar", "16000", "-f", "f32le", "-"], capture_output=True)
        self.audio = np.frombuffer(r.stdout, dtype=np.float32)
        print(f"   [second-opinion] loading Whisper {model} ...")
        try:
            self.model = WhisperModel(model, device="cuda", compute_type="float16")
        except Exception:
            self.model = WhisperModel(model, device="cpu", compute_type="int8")
        self.prompt = ("Proper nouns: " + ", ".join(lexicon_terms))[:600] if lexicon_terms else None
        self.language = language

    def hear(self, t0: float, t1: float) -> str:
        a = int(max(0.0, t0) * 16000)
        b = int(min(len(self.audio) / 16000, t1) * 16000)
        if b - a < 1600:
            return ""
        segs, _ = self.model.transcribe(self.audio[a:b], language=self.language, beam_size=5,
                                        initial_prompt=self.prompt, condition_on_previous_text=False,
                                        vad_filter=False, without_timestamps=True)
        return " ".join(s.text.strip() for s in segs).strip()


def contains_seq(hay: list[str], needle: list[str]) -> bool:
    if not needle:
        return False
    n = len(needle)
    return any(hay[i:i + n] == needle for i in range(len(hay) - n + 1))


def classify_hunk(h: Hunk, asr: list[dict], scr: list[str], lex: set[str], surf: dict[str, str],
                  min_prob: float) -> None:
    a_toks = [w["word"] for w in asr[h.a1:h.a2]]
    s_toks = scr[h.s1:h.s2]
    a_sub = [x for t in a_toks for x in norm_subtokens(t)]
    s_sub = [x for t in s_toks for x in norm_subtokens(t)]
    a_c, s_c = "".join(a_sub), "".join(s_sub)
    probs = [w.get("probability", 1.0) or 1.0 for w in asr[h.a1:h.a2]]
    pmin = min(probs) if probs else 1.0

    def neg(xs): return sum(1 for x in xs if x in NEGATIONS)
    def nums(xs): return [x for x in xs if x in NUMBER_WORDS]
    def mon(xs): return [x for x in xs if x in MONTHS]
    def lexs(toks): return [letters(re.sub(r"['\u2019]s$", "", split_punct(t)[1])) for t in toks
                            if letters(re.sub(r"['\u2019]s$", "", split_punct(t)[1])) in lex]

    a_lex, s_lex = lexs(a_toks), lexs(s_toks)

    if not a_toks and len(s_toks) >= 8:
        h.cls, h.kind = "info", "script section not in render (cut/trimmed)"
        return
    if not s_toks and len(a_toks) >= 6:
        h.cls, h.kind = "info", "unscripted speech (ad-lib / outro / CTA)"
        return
    if a_c and a_c == s_c and not any(ch.isdigit() for t in a_toks for ch in t):
        # same letters, different spacing / hyphenation / accents
        h.cls, h.kind = "autofix", "compound / hyphenation / diacritics"
        h.replacement = script_rep(s_toks, a_toks)
        return
    if neg(a_sub) != neg(s_sub):
        h.cls, h.kind = "alert", "negation / polarity differs"
        h.replacement = script_rep(s_toks, a_toks) or None
        return
    if nums(a_sub) != nums(s_sub) and (nums(a_sub) or nums(s_sub)):
        h.cls, h.kind = "alert", "number differs"
        h.replacement = None  # never auto-swap digits for words; LLM writes an override if needed
        return
    if mon(a_sub) != mon(s_sub) and (mon(a_sub) or mon(s_sub)):
        h.cls, h.kind = "alert", "date / month differs"
        h.replacement = script_rep(s_toks, a_toks) or None
        return
    if a_lex and s_lex and set(a_lex) != set(s_lex):
        h.cls, h.kind = "alert", "different proper noun spoken"
        h.replacement = script_rep(s_toks, a_toks) or None
        return
    if s_lex and not a_lex and a_toks:
        # replace only the best-matching ASR span with the lexicon run; keep the rest as spoken
        run_idx = [i for i, t in enumerate(s_toks) if letters(re.sub(r"['\u2019]s$", "", split_punct(t)[1])) in lex]
        r0, r1 = run_idx[0], run_idx[-1] + 1
        target = "".join(norm_subtokens(" ".join(s_toks[r0:r1])))
        best = (0.0, 0, 1)
        for L in range(1, min(len(a_toks), (r1 - r0) + 1) + 1):
            for st in range(0, len(a_toks) - L + 1):
                sc = ratio("".join(x for t in a_toks[st:st + L] for x in norm_subtokens(t)), target)
                if sc > best[0]:
                    best = (sc, st, st + L)
        sc, b0, b1 = best
        if b0 > 0 and len(letters(a_toks[b0 - 1])) <= 2 and letters(a_toks[b0 - 1]) not in STOPWORDS:
            sc_ext = ratio("".join(x for t in a_toks[b0 - 1:b1] for x in norm_subtokens(t)), target)
            if sc_ext >= 0.65:
                b0 -= 1
                sc = sc_ext
        if sc >= 0.3 or (len(a_toks) == 1 and len(s_toks) == 1):
            h.cls, h.kind, h.score = "autofix", f"proper noun (sim {sc:.2f})", sc
            new = []
            for i, t in enumerate(s_toks[r0:r1]):
                core = split_punct(t)[1]
                core = re.sub(r"['\u2019]s$", "", core)
                new.append(core)
            new_tokens = a_toks[:b0] + [" ".join(new)] + a_toks[b1:]
            # transfer punctuation / possessive from the replaced ASR span onto the new core
            new_tokens[b0] = transfer_surface(new_tokens[b0], a_toks[b0:b1])
            h.replacement = " ".join(new_tokens).split(" ")
            rest_a = a_toks[:b0] + a_toks[b1:]
            rest_s = s_toks[:r0] + s_toks[r1:]
            if rest_a or rest_s:
                h.note = f"kept spoken: {' '.join(rest_a)!r} (script {' '.join(rest_s)!r})"
            return
        h.cls, h.kind = "review", "possible proper-noun mishearing"
        h.replacement = script_rep(s_toks, a_toks) or None
        return
    small = len(a_sub) <= 3 and len(s_sub) <= 3
    if small and all(x in STOPWORDS for x in a_sub + s_sub):
        h.cls, h.kind = "ignore", "function-word wording"
        return
    sim = ratio(a_c, s_c) if a_c and s_c else 0.0
    h.cls = "review"
    h.kind = f"wording / possible mishearing (sim {sim:.2f}, min p {pmin:.2f})" if a_c and s_c else \
        ("extra spoken words" if a_toks else "script words not heard")
    h.replacement = script_rep(s_toks, a_toks) or ([] if a_toks else None)


def retime(words: list[dict], a1: int, a2: int, new_surface: list[str]) -> list[dict]:
    old = words[a1:a2]
    if not new_surface:
        return []
    if len(old) == len(new_surface):
        return [{**o, "word": n} for o, n in zip(old, new_surface)]
    if not old:  # insertion: zero-ish length at previous word end
        t = words[a1 - 1]["end"] if a1 > 0 else (words[0]["start"] if words else 0.0)
        return [{"word": n, "start": t, "end": t, "probability": 0.0} for n in new_surface]
    t0, t1 = old[0]["start"], old[-1]["end"]
    weights = [max(1, len(letters(n))) for n in new_surface]
    tot = sum(weights)
    out, cur = [], t0
    pmin = min((o.get("probability", 1.0) or 1.0) for o in old)
    for n, wgt in zip(new_surface, weights):
        nxt = cur + (t1 - t0) * wgt / tot
        out.append({"word": n, "start": round(cur, 3), "end": round(nxt, 3), "probability": pmin,
                    "segment_index": old[0].get("segment_index")})
        cur = nxt
    return out


def apply_overrides(words: list[dict], overrides: list[dict]) -> list[str]:
    """overrides: [{"find": "old words", "replace": "new words", "near": seconds(optional)}]."""
    log = []
    for ov in overrides:
        if ov.get("keep"):
            continue
        find = [x for t in ov["find"].split() for x in norm_subtokens(t)]
        if not find:
            continue
        near = ov.get("near")
        best = None
        for i in range(len(words)):
            acc, j = [], i
            while j < len(words) and len(acc) < len(find):
                acc += norm_subtokens(words[j]["word"])
                j += 1
            if acc == find:
                d = abs(words[i]["start"] - near) if near is not None else 0
                if best is None or d < best[0]:
                    best = (d, i, j)
                if near is None:
                    break
        if best is None:
            log.append(f"override NOT FOUND: {ov['find']!r}")
            continue
        _, i, j = best
        old = " ".join(w["word"] for w in words[i:j])
        new_tokens = ov["replace"].split() if ov["replace"].strip() else []
        if new_tokens:
            new_tokens[-1] = transfer_surface(new_tokens[-1], [words[j - 1]["word"]])
            lead = words[i]["word"]
            if lead[:1].isupper() and new_tokens[0][:1].islower():
                new_tokens[0] = new_tokens[0][:1].upper() + new_tokens[0][1:]
        words[i:j] = retime(words, i, j, new_tokens)
        log.append(f"override @ {s_to_tc(words[i]['start'] if i < len(words) else 0)}: {old!r} -> {ov['replace']!r}")
    return log


def cmd_repair(args) -> int:
    P = resolve_paths(args.target)
    src = Path(args.raw) if args.raw else P.words_raw
    if not src.exists():
        raise SystemExit(f"Raw words JSON not found: {src} (run transcribe.py --word-json first)")
    data = json.loads(src.read_text(encoding="utf-8"))
    segs = data.get("segments") or []
    if not segs or not all("words" in s for s in segs):
        raise SystemExit("Raw JSON lacks segments[].words; re-run transcribe.py with --word-json.")
    # flatten cleaned segment words (exact SRT source) with cue index
    words: list[dict] = []
    for ci, s in enumerate(segs):
        for w in s["words"]:
            words.append({"word": w["word"], "start": w["start"], "end": w["end"],
                          "probability": w.get("probability", 1.0), "segment_index": ci})
    cue_bounds = [(s["start"], s["end"]) for s in segs]
    asr_tokens = [w["word"] for w in words]

    script_path, ranking = pick_script_by_overlap(P, asr_tokens, args.script)
    report: dict = {"source": str(src), "script": str(script_path) if script_path else None,
                    "script_ranking": ranking, "hunks": [], "overrides_log": []}
    hunks: list[Hunk] = []
    if script_path and script_path.exists():
        script_text = script_path.read_text(encoding="utf-8", errors="replace")
        scr_tokens, _ = tokenize_script(script_text)
        extra = ""
        for e in (args.extra_lexicon_source or []):
            if Path(e).exists():
                extra += "\n" + Path(e).read_text(encoding="utf-8", errors="replace")
        terms = []
        for t in (args.lexicon or []):
            terms += [x.strip() for x in (Path(t).read_text(encoding="utf-8").split("\n") if Path(t).exists() else t.split(",")) if x.strip()]
        lex = build_lexicon(scr_tokens, extra, terms)
        surf = lexicon_surface_map(scr_tokens)
        al = align(asr_tokens, scr_tokens)

        # 1) equal regions: adopt script spelling for proper nouns / diacritics / compounds
        for tag, i1, i2, j1, j2 in al.opcodes:
            if tag != "equal":
                continue
            k = i1
            while k < i2:
                at = al.asr.owner[k]
                st_ = al.scr.owner[j1 + (k - i1)]
                # extend to a token-aligned group
                ka = k
                a_set, s_set = {at}, {st_}
                while True:
                    ka += 1
                    if ka >= i2:
                        break
                    na, ns = al.asr.owner[ka], al.scr.owner[j1 + (ka - i1)]
                    if na in a_set or ns in s_set:
                        a_set.add(na); s_set.add(ns)
                        continue
                    break
                a_ids, s_ids = sorted(a_set), sorted(s_set)
                # require the group to cover the tokens completely
                full_a = all(al.asr.owner[x] in a_set for x in range(al.asr.first[a_ids[0]], al.asr.first[a_ids[-1]] + len(norm_subtokens(asr_tokens[a_ids[-1]])))) if a_ids else False
                a_s = [asr_tokens[x] for x in a_ids]
                s_s = [scr_tokens[x] for x in s_ids]
                a_core = " ".join(split_punct(x)[1] for x in a_s)
                s_core = " ".join(split_punct(x)[1] for x in s_s)
                if full_a and letters(a_core) == letters(s_core) and a_core != s_core \
                        and not any(ch.isdigit() for ch in a_core):
                    is_lex = any(letters(re.sub(r"['\u2019]s$", "", split_punct(x)[1])) in lex for x in s_s)
                    has_mark = any(("-" in x) or deaccent(x) != x for x in s_s)
                    if is_lex or (has_mark and len(a_s) != len(s_s)) or (deaccent(s_core) != s_core):
                        rep = [split_punct(x)[1] for x in s_s]
                        rep[-1] = transfer_surface(rep[-1], [a_s[-1]])
                        if split_punct(a_s[0])[1][:1].isupper() and rep[0][:1].islower():
                            rep[0] = rep[0][:1].upper() + rep[0][1:]
                        hunks.append(Hunk(a_ids[0], a_ids[-1] + 1, s_ids[0], s_ids[-1] + 1,
                                          cls="autofix", kind="spelling / diacritics / compound",
                                          replacement=rep))
                k = ka

        # 2) non-equal regions, expanded to whole tokens and merged
        raw_h = []
        for tag, i1, i2, j1, j2 in al.opcodes:
            if tag == "equal":
                continue
            a1, a2 = token_range(al.asr, i1, i2, len(asr_tokens))
            s1, s2 = token_range(al.scr, j1, j2, len(scr_tokens))
            raw_h.append([a1, a2, s1, s2])
        merged = []
        for hh in raw_h:
            if merged and (hh[0] < merged[-1][1] or (hh[0] == merged[-1][1] and hh[0] > merged[-1][0] and hh[2] <= merged[-1][3])):
                merged[-1][1] = max(merged[-1][1], hh[1]); merged[-1][3] = max(merged[-1][3], hh[3])
            else:
                merged.append(hh)
        # leading / trailing script outside the render
        for a1, a2, s1, s2 in merged:
            h = Hunk(a1, a2, s1, s2)
            if a1 == a2 == 0 or a1 == a2 == len(asr_tokens):
                if s2 - s1 >= 8:
                    h.cls, h.kind = "info", ("script opening not in render (trimmed intro)" if a1 == 0
                                             else "script ending not in render")
                    hunks.append(h)
                continue
            classify_hunk(h, words, scr_tokens, lex, surf, args.min_prob)
            hunks.append(h)

        # drop equal-region autofixes overlapping non-equal hunks
        hunks.sort(key=lambda x: (x.a1, x.a2))

        # 3) targeted second opinion
        if args.second_opinion:
            targets = [h for h in hunks if h.cls in ("review", "alert") or (h.cls == "autofix" and h.score < 0.45)]
            if targets and P.video:
                lex_terms = sorted({surf.get(k, k) for k in lex})
                so = SecondOpinion(P.video, args.track, lex_terms, args.second_model, args.language)
                for h in targets:
                    if h.a1 < h.a2:
                        t0, t1 = words[h.a1]["start"], words[h.a2 - 1]["end"]
                    else:
                        t0 = words[h.a1 - 1]["end"] if h.a1 > 0 else 0.0
                        t1 = words[h.a1]["start"] if h.a1 < len(words) else t0 + 0.5
                    heard = so.hear(t0 - args.pad, t1 + args.pad)
                    hs = [x for t in heard.split() for x in norm_subtokens(t)]
                    a_sub = [x for t in asr_tokens[h.a1:h.a2] for x in norm_subtokens(t)]
                    s_sub = [x for t in scr_tokens[h.s1:h.s2] for x in norm_subtokens(t)]
                    in_s = contains_seq(hs, s_sub) if s_sub else False
                    in_a = contains_seq(hs, a_sub) if a_sub else False
                    if s_sub and not a_sub:
                        in_a = not in_s
                    if a_sub and not s_sub:
                        in_s = not in_a
                    h.heard = heard
                    h.second = "script" if in_s and not in_a else "asr" if in_a and not in_s else "inconclusive"
                    if h.second == "script" and h.cls in ("review", "alert"):
                        if h.kind == "number differs" or h.replacement is None:
                            h.note = (h.note + "; " if h.note else "") + "second opinion confirms script; add numeric override"
                        else:
                            h.note = (h.note + "; " if h.note else "") + f"second opinion confirms script -> fixed (was {h.cls}: {h.kind})"
                            h.cls = "autofix"
                            h.replacement = script_rep(scr_tokens[h.s1:h.s2], asr_tokens[h.a1:h.a2]) if h.s2 > h.s1 else []
                    elif h.second == "asr" and h.cls == "alert":
                        h.kind = "CONFIRMED SPOKEN: " + h.kind
                    elif h.second == "asr" and h.cls == "review":
                        h.cls, h.kind = "ignore", "spoken variation (second opinion agrees with ASR)"

        # 4) apply autofixes (non-overlapping, right to left)
        applied = [h for h in hunks if h.cls == "autofix" and h.replacement is not None]
        taken: list[tuple[int, int]] = []
        chosen = []
        for h in sorted(applied, key=lambda x: (x.a1, -(x.a2 - x.a1))):
            if any(not (h.a2 <= a or h.a1 >= b) for a, b in taken) and h.a2 > h.a1:
                h.note = (h.note + "; " if h.note else "") + "skipped (overlap)"
                continue
            taken.append((h.a1, h.a2))
            chosen.append(h)
        # record display text before mutation
        for h in hunks:
            h_asr = " ".join(asr_tokens[h.a1:h.a2])
            h_scr = " ".join(scr_tokens[h.s1:h.s2])
            t = words[h.a1]["start"] if h.a1 < len(words) else (words[-1]["end"] if words else 0)
            report["hunks"].append({"time": s_to_tc(t), "seconds": round(t, 3), "cue": words[min(h.a1, len(words) - 1)]["segment_index"] + 1,
                                    "class": h.cls, "kind": h.kind, "asr": h_asr, "script": h_scr,
                                    "replacement": " ".join(h.replacement) if h.replacement else None,
                                    "second_opinion": h.second, "heard": h.heard, "note": h.note})
        for h in sorted(chosen, key=lambda x: x.a1, reverse=True):
            words[h.a1:h.a2] = retime(words, h.a1, h.a2, h.replacement)
    else:
        print("   ! No reference script found - only overrides / structural checks applied.")

    # 5) overrides
    ov_path = Path(args.overrides) if args.overrides else (P.overrides if P.overrides.exists() else None)
    if ov_path and ov_path.exists():
        ovs = json.loads(ov_path.read_text(encoding="utf-8"))
        report["overrides_log"] = apply_overrides(words, ovs)

    # 6) rebuild cues from corrected words (timings locked to original cues)
    cues = [{"start": a, "end": b, "words": []} for a, b in cue_bounds]
    for w in words:
        ci = w.get("segment_index")
        if ci is None or not (0 <= ci < len(cues)):
            mid = (w["start"] + w["end"]) / 2
            ci = min(range(len(cues)), key=lambda k: 0 if cues[k]["start"] <= mid <= cues[k]["end"]
                     else min(abs(mid - cues[k]["start"]), abs(mid - cues[k]["end"])))
            w["segment_index"] = ci
        cues[ci]["words"].append(w)
    out_cues = []
    for c in cues:
        text = " ".join(w["word"] for w in c["words"]).strip()
        text = re.sub(r"\s+([,.;:!?])", r"\1", text)
        out_cues.append({"start": c["start"], "end": c["end"], "text": text or "..."})

    # 7) structural QA on the final words
    qa = structural_qa(words, out_cues, data.get("duration") or 0.0)
    report["qa"] = qa

    if args.dry_run:
        print_report(report, P, write=False)
        return 0

    write_srt(P.srt, out_cues)
    P.srt_en.write_bytes(P.srt.read_bytes())
    master = {k: v for k, v in data.items() if k not in ("words", "segments", "word_count")}
    flat = []
    for i, w in enumerate(words):
        flat.append({"index": i, "word": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3),
                     "probability": round(float(w.get("probability", 1.0) or 0.0), 4), "segment_index": w["segment_index"]})
    master["word_count"] = len(flat)
    master["words"] = flat
    master["segments"] = [{"id": i + 1, "start": c["start"], "end": c["end"], "text": oc["text"],
                           "words": [{k: fw[k] for k in ("word", "start", "end", "probability")} for fw in flat if fw["segment_index"] == i]}
                          for i, (c, oc) in enumerate(zip(cues, out_cues))]
    master["repaired_from"] = src.name
    master["repaired_against"] = report["script"]
    if P.video and "source_fingerprint" not in master:
        master["source_fingerprint"] = render_fingerprint(P.video)
    if not master.get("duration") and master.get("source_fingerprint"):
        master["duration"] = master["source_fingerprint"].get("duration")
    P.words.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
    print_report(report, P, write=True)
    print(f"\nWrote {P.srt.name} + {P.srt_en.name} ({len(out_cues)} cues, byte-identical) and {P.words.name} ({len(flat)} words).")
    return 0


def structural_qa(words: list[dict], cues: list[dict], duration: float) -> dict:
    qa: dict = {"repeated_takes": [], "abrupt_cuts": [], "short_numeric": [], "low_confidence": 0}
    toks = [(letters(w["word"]), w["start"], w["word"]) for w in words]
    seen: dict = {}
    for i in range(len(toks) - 7):
        ng = tuple(t[0] for t in toks[i:i + 8])
        if not all(ng):
            continue
        if ng in seen and toks[i][1] - seen[ng] >= 10.0:
            qa["repeated_takes"].append({"first": s_to_tc(seen[ng]), "again": s_to_tc(toks[i][1]),
                                         "text": " ".join(t[2] for t in toks[i:i + 8])})
        seen.setdefault(ng, toks[i][1])
    weak = {"the", "a", "an", "of", "to", "and", "each", "some", "at", "in", "on", "for", "with", "my", "your", "their", "his", "her"}
    for i in range(1, len(words)):
        gap = words[i]["start"] - words[i - 1]["end"]
        prev = words[i - 1]["word"]
        if gap >= 1.5 and not is_sentence_end(prev) and not prev.endswith(",") and letters(prev) in weak:
            ctx = " ".join(w["word"] for w in words[max(0, i - 6):i])
            qa["abrupt_cuts"].append({"time": s_to_tc(words[i - 1]["end"]), "gap": round(gap, 2),
                                      "text": f"...{ctx} || {' '.join(w['word'] for w in words[i:i + 5])}..."})
    for w in words:
        if re.search(r"[\d$%]", w["word"]) and (w["end"] - w["start"]) < 0.12:
            qa["short_numeric"].append({"time": s_to_tc(w["start"]), "word": w["word"], "dur": round(w["end"] - w["start"], 3)})
    qa["low_confidence"] = sum(1 for w in words if (w.get("probability") or 1.0) < 0.5)
    return qa


def print_report(report: dict, P: Paths, write: bool) -> None:
    H = report["hunks"]
    order = {"alert": 0, "review": 1, "info": 2, "autofix": 3, "ignore": 4}
    counts = {k: sum(1 for h in H if h["class"] == k) for k in order}
    lines = [f"# Repair report - {P.base}", "",
             f"- Source: `{Path(report['source']).name}`",
             f"- Script: `{Path(report['script']).name if report['script'] else 'NONE'}`" +
             (f" (overlap ranking: {report['script_ranking']})" if report.get("script_ranking") and len(report["script_ranking"]) > 1 else ""),
             f"- Counts: " + ", ".join(f"{k} {v}" for k, v in counts.items()), ""]
    qa = report.get("qa", {})
    alerts = [h for h in H if h["class"] == "alert"]
    if alerts or qa.get("repeated_takes") or qa.get("abrupt_cuts"):
        lines.append("## ALERTS (check before upload)")
        for h in alerts:
            so = f" | second opinion: {h['second_opinion']} heard {h['heard']!r}" if h["second_opinion"] else ""
            lines.append(f"- **{h['time']}** (cue {h['cue']}) {h['kind']}: spoken `{h['asr']}` vs script `{h['script']}`{so}")
        for r in qa.get("repeated_takes", []):
            lines.append(f"- **{r['again']}** repeated take of {r['first']}: `{r['text']}`")
        for c in qa.get("abrupt_cuts", []):
            lines.append(f"- **{c['time']}** possible abrupt cut (gap {c['gap']}s): `{c['text']}`")
        lines.append("")
    for cls, title in (("review", "Review (LLM decides; add to overrides JSON if it is an ASR error)"),
                       ("info", "Structural info"), ("autofix", "Auto-fixed"), ("ignore", "Ignored (kept as spoken)")):
        items = [h for h in H if h["class"] == cls]
        if not items:
            continue
        lines.append(f"## {title} - {len(items)}")
        for h in items:
            extra = f" -> `{h['replacement']}`" if cls == "autofix" and h["replacement"] else \
                (f" (suggest `{h['script']}`)" if cls == "review" and h["script"] else "")
            so = f" [2nd: {h['second_opinion']} {h['heard']!r}]" if h["second_opinion"] else ""
            note = f" - {h['note']}" if h["note"] else ""
            body = f"`{h['asr']}`" if cls != "info" else f"`{(h['script'] or h['asr'])[:90]}`"
            if cls in ("ignore",) and h["script"]:
                body += f" (script `{h['script']}`)"
            lines.append(f"- {h['time']} c{h['cue']} {h['kind']}: {body}{extra}{so}{note}")
        lines.append("")
    if report.get("overrides_log"):
        lines.append("## Overrides applied")
        lines += [f"- {x}" for x in report["overrides_log"]]
        lines.append("")
    if qa.get("short_numeric"):
        lines.append(f"- short numeric tokens (<0.12s): {qa['short_numeric']}")
    lines.append(f"- low-confidence words (<0.5): {qa.get('low_confidence', 0)}")
    lines.append("")
    lines.append("Overrides format (`<base>_overrides.json`): "
                 '`[{"find": "spoken words", "replace": "corrected words", "near": 123.4}]`; rerun `repair`.')
    md = "\n".join(lines)
    print(md)
    if write:
        P.report_md.write_text(md + "\n", encoding="utf-8")
        P.report_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nReport: {P.report_md}")


# ----------------------------------------------------------------------------------------------
# chapters
# ----------------------------------------------------------------------------------------------
def cmd_chapters(args) -> int:
    P = resolve_paths(args.target)
    wpath = P.words if P.words.exists() else P.words_raw
    data = json.loads(wpath.read_text(encoding="utf-8"))
    words = data["words"]
    asr_tokens = [w["word"] for w in words]
    script_path, _ = pick_script_by_overlap(P, asr_tokens, args.script)
    if not script_path:
        raise SystemExit("No reference script found; pass --script.")
    toks, paras = tokenize_script(script_path.read_text(encoding="utf-8", errors="replace"))
    al = align(asr_tokens, toks)
    s2a = {}
    for a_i, s_i in al.asr_to_scr_tok.items():
        s2a.setdefault(s_i, a_i)
    duration = data.get("duration") or (render_fingerprint(P.video)["duration"] if P.video else words[-1]["end"])
    cands = []
    n_para = max(paras) + 1 if paras else 0
    for pi in range(n_para):
        idxs = [i for i, p in enumerate(paras) if p == pi]
        if not idxs:
            continue
        look = idxs[: max(4, len(idxs) // 4)]
        hit = next((s2a[i] for i in look if i in s2a), None)
        if hit is None:
            continue
        # walk back to the sentence start in the ASR stream (the paragraph may open with an ad-lib)
        a = hit
        while a > 0 and not is_sentence_end(words[a - 1]["word"]) and hit - a < 8:
            a -= 1
        cands.append({"para": pi + 1, "t": words[a]["start"], "opening": " ".join(asr_tokens[a:a + 14]),
                      "script": " ".join(toks[idxs[0]:idxs[0] + 10])})
    cands.sort(key=lambda c: c["t"])
    # monotonic de-dup
    mono = []
    for c in cands:
        if not mono or c["t"] > mono[-1]["t"] + 1.0:
            mono.append(c)
    if mono:
        mono[0]["t"] = 0.0
    chosen = []
    for c in mono:
        if not chosen:
            chosen.append(c)
            continue
        if c["t"] - chosen[-1]["t"] >= args.min_gap and duration - c["t"] >= max(args.min_gap, 10):
            chosen.append(c)
    while args.max and len(chosen) > args.max:
        spans = [((chosen[i + 1]["t"] if i + 1 < len(chosen) else duration) - chosen[i]["t"], i) for i in range(1, len(chosen))]
        _, drop = min(spans)
        chosen.pop(drop)

    def mmss(t):
        t = int(t)
        return f"{t // 3600}:{(t % 3600) // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60:02d}:{t % 60:02d}"
    lines = [f"# Chapter candidates - {P.base}", "",
             f"Script `{script_path.name}`, {len(mono)} aligned paragraphs, {len(chosen)} chapters after min-gap {args.min_gap}s"
             + (f", max {args.max}" if args.max else "") + f", duration {duration:.3f}s.", "",
             "| Start | Len | Para | Spoken opening (label this) |", "|---|---:|---:|---|"]
    for i, c in enumerate(chosen):
        nxt = chosen[i + 1]["t"] if i + 1 < len(chosen) else duration
        lines.append(f"| {mmss(c['t'])} | {nxt - c['t']:.0f}s | {c['para']} | {c['opening']} |")
    lines.append("")
    lines.append("All aligned paragraph starts (for manual merging):")
    lines += [f"- {mmss(c['t'])} (para {c['para']}): {c['opening']}" for c in mono]
    md = "\n".join(lines)
    print(md)
    if not args.no_write:
        P.chapters_md.write_text(md + "\n", encoding="utf-8")
        print(f"\nSaved: {P.chapters_md}")
    return 0


# ----------------------------------------------------------------------------------------------
# validate
# ----------------------------------------------------------------------------------------------
class V:
    def __init__(self):
        self.fail: list[str] = []
        self.warn: list[str] = []
        self.ok: list[str] = []

    def check(self, cond: bool, ok: str, bad: str):
        (self.ok.append(ok) if cond else self.fail.append(bad))


def effective_tag_len(tags: list[str]) -> int:
    return sum(len(t) for t in tags) + max(0, len(tags) - 1) + sum(2 for t in tags if " " in t)


def numbers_in(text: str) -> set[str]:
    out = set()
    for m in re.finditer(r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?", text):
        ip = m.group(1).replace(",", "")
        dp = m.group(2)
        v = ip + ("." + dp if dp else "")
        out.add(v.rstrip("0").rstrip(".") if "." in v else v)
    return out


def validate_youtube(v: V, txt_path: Path, json_path: Path, duration: float | None, mode: str,
                     source_text: str, extra_text: str) -> None:
    txt = txt_path.read_text(encoding="utf-8")
    blocks = re.findall(r"```[^\n]*\r?\n(.*?)\r?\n?```", txt, flags=re.S)
    v.check(len(blocks) == 5, "TXT has 5 fenced blocks", f"TXT has {len(blocks)} fenced blocks (need 5)")
    if len(blocks) != 5:
        return
    t1, t2, t3, desc_full, raw_tags = [b.strip("\r\n") for b in blocks]
    for i, t in enumerate((t1, t2, t3), 1):
        v.check(1 <= len(t) <= 100 and "<" not in t and ">" not in t and "\n" not in t,
                f"Title {i} ok ({len(t)} chars)", f"Title {i} invalid ({len(t)} chars / newline / <>)")
    y = json.loads(json_path.read_text(encoding="utf-8"))
    if isinstance(y, list):
        v.fail.append("youtube.json is an array; single upload must be an object")
        return
    v.check(set(y) == {"title", "description", "hashtags", "tags"}, "JSON schema keys exact", f"JSON keys {sorted(y)}")
    v.check(isinstance(y.get("title"), str) and isinstance(y.get("description"), str)
            and isinstance(y.get("hashtags"), list) and isinstance(y.get("tags"), list)
            and all(isinstance(x, str) for x in y.get("hashtags", []) + y.get("tags", [])),
            "JSON types ok", "JSON types wrong")
    v.check(y.get("title") == t1, "JSON title == Title 1", "JSON title != Title 1")
    hashtags = y.get("hashtags", [])
    recon = (y.get("description", "") + ("\n\n" + " ".join(hashtags) if hashtags else "")).strip()
    v.check(recon == desc_full.strip(), "Description round-trip exact (yt.py assembly)",
            "Reconstructed description != TXT block 4")
    nbytes = len(recon.encode("utf-8"))
    v.check(nbytes <= 5000, f"Description {nbytes}/5000 UTF-8 bytes", f"Description {nbytes} bytes > 5000")
    v.check("<" not in recon and ">" not in recon and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", recon),
            "Description free of <> / control chars", "Description has <, > or control characters")
    last = y.get("description", "").strip().splitlines()[-1:] or [""]
    v.check(not re.fullmatch(r"(#\w+\s*)+", last[0].strip() or "x"), "No terminal hashtag line inside JSON description",
            "JSON description ends with a hashtag line (duplicated)")
    v.check(len(hashtags) == len(set(h.lower() for h in hashtags)), "Hashtags unique", "Duplicate hashtags")
    v.check(all(re.fullmatch(r"#\w+", h) for h in hashtags), "Hashtags well-formed", "Malformed hashtag")
    if len(hashtags) > 3:
        v.warn.append(f"{len(hashtags)} hashtags (house preference 0-3)")
    tags = y.get("tags", [])
    txt_tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
    v.check(tags == txt_tags, "Tags TXT == JSON (order kept)", "Tags differ between TXT and JSON")
    v.check(len(tags) <= 15, f"{len(tags)}/15 tags", f"{len(tags)} tags > 15 (yt.py)")
    v.check(len(tags) == len({t.lower() for t in tags}), "Tags unique", "Duplicate tags")
    bad = [t for t in tags if not (1 <= len(t) <= 30 and re.fullmatch(r"[A-Za-z0-9 ]+", t))]
    v.check(not bad, "Tags pass yt.py sanitizer (ASCII alnum/space, <=30)", f"Tags failing yt.py sanitizer: {bad}")
    eff = effective_tag_len(tags)
    v.check(eff <= 500, f"Effective tag length {eff}/500", f"Effective tag length {eff} > 500")
    desc = y.get("description", "")
    ch = re.findall(r"^\s*((?:\d+:)?\d{1,2}:\d{2})\s+\S.*$", desc, flags=re.M)
    if mode == "long" and ch:
        secs = []
        for c in ch:
            parts = [int(x) for x in c.split(":")]
            secs.append(parts[0] * 3600 + parts[1] * 60 + parts[2] if len(parts) == 3 else parts[0] * 60 + parts[1])
        end = duration or (secs[-1] + 10)
        problems = []
        if secs[0] != 0:
            problems.append("first chapter not 00:00")
        if len(secs) < 3:
            problems.append("fewer than 3 chapters")
        for i, s in enumerate(secs):
            nxt = secs[i + 1] if i + 1 < len(secs) else end
            if i and s <= secs[i - 1]:
                problems.append(f"{ch[i]} not ascending")
            if nxt - s < 10:
                problems.append(f"{ch[i]} shorter than 10s")
            if duration and s >= duration:
                problems.append(f"{ch[i]} beyond render end")
        v.check(not problems, f"{len(secs)} chapters valid (00:00..{ch[-1]}, render {duration or 0:.1f}s)",
                "Chapters invalid: " + "; ".join(problems))
    elif mode == "short" and ch:
        v.warn.append("Short description contains timestamp lines (Shorts do not need chapters)")
    # numeric claims cross-check (warning only)
    body = "\n".join(l for l in desc.splitlines() if not re.match(r"^\s*(?:\d+:)?\d{1,2}:\d{2}\s", l))
    claimed = numbers_in(body + " " + t1)
    have = numbers_in(source_text) | numbers_in(extra_text)
    # spoken words for small integers
    for w in re.findall(r"[a-z]+", source_text.lower()):
        if w in ONES:
            have.add(str(ONES.index(w)))
    missing = sorted(c for c in claimed if c not in have)
    if missing:
        v.warn.append(f"Numbers in title/description not found in transcript{' or sources' if extra_text else ''}: {missing}")
    else:
        v.ok.append(f"All {len(claimed)} numbers in title/description appear in transcript/sources")


def cmd_validate(args) -> int:
    P = resolve_paths(args.target)
    v = V()
    duration = None
    if P.video:
        fp = render_fingerprint(P.video)
        duration = fp["duration"]
    # words JSON
    if P.words.exists():
        d = json.loads(P.words.read_text(encoding="utf-8"))
        ws = d.get("words", [])
        v.check(d.get("aligned_with_whisperx") is True, "words.json aligned_with_whisperx", "words.json not WhisperX-aligned")
        v.check(d.get("word_count") == len(ws), f"words.json word_count == {len(ws)}", "word_count mismatch")
        lim = (duration or 1e9) + 1.0
        bad = sum(1 for w in ws if not (0 <= w["start"] <= w["end"] <= lim))
        nm = sum(1 for i in range(1, len(ws)) if ws[i]["start"] < ws[i - 1]["start"])
        v.check(bad == 0 and nm == 0, "words.json timestamps valid & monotonic", f"bad_ts={bad} non_monotonic={nm}")
        sn = [w["word"] for w in ws if re.search(r"[\d$%]", w["word"]) and w["end"] - w["start"] < 0.12]
        if sn:
            v.warn.append(f"Short numeric tokens (<0.12s): {sn}")
        jf = d.get("source_fingerprint")
        if P.video and jf and not fingerprints_match(jf, fp):
            v.fail.append("words.json fingerprint does not match the render (stale)")
        if not d.get("duration"):
            v.warn.append("words.json duration is 0/missing")
    elif not args.seo_only:
        v.fail.append(f"Missing {P.words.name}")
    # SRT
    src_text = ""
    if P.srt.exists():
        cues = parse_srt(P.srt)
        src_text = " ".join(c["text"] for c in cues)
        seq_ok = all(c["index"] == i for i, c in enumerate(cues, 1))
        v.check(seq_ok, f"SRT {len(cues)} cues sequential", "SRT numbering not sequential 1..N")
        lim = (duration or 1e9) + 0.5
        tc_ok = all(0 <= c["start"] <= c["end"] <= lim for c in cues)
        ov = sum(1 for i in range(1, len(cues)) if cues[i]["start"] < cues[i - 1]["end"] - 0.001)
        v.check(tc_ok, "SRT timecodes within render", "SRT timecodes out of range")
        if ov:
            v.warn.append(f"{ov} overlapping SRT cues")
        if P.srt_en.exists():
            v.check(P.srt.read_bytes() == P.srt_en.read_bytes(), "SRT == -en.srt byte-identical", "SRT and -en.srt differ")
        else:
            v.fail.append(f"Missing {P.srt_en.name}")
        for lang in ("zh", "id"):
            lp = P.out_dir / f"{P.sub_base}-{lang}.srt"
            if lp.exists():
                lc = parse_srt(lp)
                v.check(len(lc) == len(cues) and all(a["tc"] == b["tc"] for a, b in zip(lc, cues)),
                        f"-{lang}.srt timecodes locked to English", f"-{lang}.srt cue count/timecodes differ from English")
        if list(P.out_dir.glob(f"{glob.escape(P.sub_base)}-cn.srt")):
            v.fail.append("Found -cn.srt (must be -zh.srt)")
    elif not args.seo_only:
        v.fail.append(f"Missing {P.srt.name}")
    # YouTube
    if P.yt_txt.exists() or P.yt_json.exists():
        if P.yt_txt.exists() and P.yt_json.exists():
            extra = ""
            for e in args.sources or []:
                if Path(e).exists():
                    extra += "\n" + Path(e).read_text(encoding="utf-8", errors="replace")
            if not args.sources and P.docs_dir:
                for e in P.docs_dir.glob("*.md"):
                    extra += "\n" + e.read_text(encoding="utf-8", errors="replace")
            validate_youtube(v, P.yt_txt, P.yt_json, duration, args.mode, src_text, extra)
        else:
            v.fail.append("Only one of -youtube.txt / -youtube.json exists")
        stray = [p.name for p in P.seo_dir.glob("*.json") if p != P.yt_json and p.name != "main.json"
                 and not p.name.endswith("-shorts.json") and isinstance(_safe_json(p), dict)
                 and {"title", "description"} <= set(_safe_json(p) or {})]
        if stray:
            v.fail.append(f"Extra single-object uploader JSON(s) in {P.seo_dir.name}: {stray}")
        bfp = read_brief_fingerprint(P.packaging)
        if P.video and bfp and not fingerprints_match(bfp, fp):
            v.fail.append("Packaging brief fingerprint does not match the render (stale SEO)")
        elif P.video and P.packaging.exists() and not bfp:
            v.warn.append("Packaging brief has no render fingerprint (run `seo_tools.py stamp`)")
    for sj in [Path(x) for x in (args.shorts_json or [])]:
        arr = json.loads(sj.read_text(encoding="utf-8"))
        ok = isinstance(arr, list) and all(isinstance(e, dict) and set(e) == {"filename", "title", "description", "hashtags", "tags"} for e in arr)
        names = [e.get("filename") for e in arr] if isinstance(arr, list) else []
        v.check(ok and all(names) and len(names) == len(set(names)), f"{sj.name}: {len(names)} entries, unique filenames",
                f"{sj.name}: invalid batch schema or duplicate/empty filenames")
    print(f"Validate: {P.base}" + (f"  (render {duration:.3f}s)" if duration else ""))
    for x in v.ok:
        print(f"  [PASS] {x}")
    for x in v.warn:
        print(f"  [WARN] {x}")
    for x in v.fail:
        print(f"  [FAIL] {x}")
    print(f"RESULT: {'FAIL' if v.fail else 'PASS'} ({len(v.ok)} pass, {len(v.warn)} warn, {len(v.fail)} fail)")
    return 1 if v.fail else 0


def _safe_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


# ----------------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("audio", help="fast audio-track audit")
    a.add_argument("target"); a.add_argument("--windows", type=int, default=8); a.add_argument("--window-len", type=float, default=8.0)
    a.add_argument("--json", action="store_true"); a.set_defaults(func=cmd_audio)

    s = sub.add_parser("stale", help="which stages must rerun for this render")
    s.add_argument("target"); s.add_argument("--json", action="store_true"); s.set_defaults(func=cmd_stale)

    st = sub.add_parser("stamp", help="write render fingerprint into words JSON + packaging brief")
    st.add_argument("target"); st.add_argument("--words-only", action="store_true"); st.set_defaults(func=cmd_stamp)

    r = sub.add_parser("repair", help="script-anchored transcript repair -> SRT, -en.srt, words.json")
    r.add_argument("target")
    r.add_argument("--raw", help="raw words JSON (default <json_dir>/<base>_words_raw.json)")
    r.add_argument("--script", help="reference script (default: best-overlap *teleprompter*/*monologue*/*essay*/*script* in 01_Docs)")
    r.add_argument("--lexicon", action="append", help="extra proper nouns: comma list or file (one per line)")
    r.add_argument("--extra-lexicon-source", action="append", help="extra doc to mine proper nouns from (e.g. evidence notes)")
    r.add_argument("--overrides", help="overrides JSON (default <json_dir>/<base>_overrides.json if present)")
    r.add_argument("--second-opinion", action="store_true", help="re-decode flagged spans with Whisper to resolve ASR error vs spoken slip")
    r.add_argument("--second-model", default="large-v3")
    r.add_argument("--track", type=int, default=1, help="1-based audio track for second opinion")
    r.add_argument("--language", default="en")
    r.add_argument("--pad", type=float, default=1.2, help="seconds of context around each re-decoded span")
    r.add_argument("--min-prob", type=float, default=0.75)
    r.add_argument("--dry-run", action="store_true")
    r.set_defaults(func=cmd_repair)

    c = sub.add_parser("chapters", help="chapter candidates from script paragraphs")
    c.add_argument("target"); c.add_argument("--script"); c.add_argument("--min-gap", type=float, default=25.0)
    c.add_argument("--max", type=int, default=0); c.add_argument("--no-write", action="store_true"); c.set_defaults(func=cmd_chapters)

    v = sub.add_parser("validate", help="hard-constraint validation of subtitles + YouTube sidecars")
    v.add_argument("target"); v.add_argument("--mode", choices=["long", "short"], default="long")
    v.add_argument("--sources", action="append", help="extra docs allowed to supply numbers in the description")
    v.add_argument("--shorts-json", action="append", help="batch Shorts JSON array(s) to validate")
    v.add_argument("--seo-only", action="store_true"); v.set_defaults(func=cmd_validate)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
