"""Monotonic sequence alignment of observed ASR words against reference monologue script (§2)."""

from __future__ import annotations

from collections import defaultdict
import re
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz

from speech_edit_engine.schemas import SCHEMA_VERSION, read_json, write_json


def normalize_token(text: str) -> str:
    """Normalize a word for lexical matching without altering raw ASR text."""
    return re.sub(r"[^a-z0-9']", "", text.lower()).strip("'")


def parse_script_lines(script_path: str | Path) -> list[dict[str, Any]]:
    """Parse monologue script into numbered non-empty lines and word tokens."""
    path = Path(script_path)
    lines = path.read_text(encoding="utf-8").splitlines()
    parsed: list[dict[str, Any]] = []
    word_cursor = 0
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        tokens = [normalize_token(t) for t in stripped.split()]
        tokens = [t for t in tokens if t]
        parsed.append(
            {
                "line_no": idx,
                "text": stripped,
                "tokens": tokens,
                "script_word_start": word_cursor,
                "script_word_end": word_cursor + len(tokens),
            }
        )
        word_cursor += len(tokens)
    return parsed


def rank_script_candidates(
    words: list[dict[str, Any]],
    candidate_paths: list[str | Path],
) -> list[dict[str, Any]]:
    """Rank candidate teleprompter/script files by normalized bigram recall against observed words."""
    obs = [normalize_token(w.get("raw_text", w.get("text", ""))) for w in words]
    obs = [t for t in obs if t]
    obs_bg = set(zip(obs, obs[1:]))
    ranked: list[dict[str, Any]] = []
    for cp in candidate_paths:
        p = Path(cp)
        if not p.exists():
            continue
        parsed = parse_script_lines(p)
        toks = [t for ln in parsed for t in ln["tokens"]]
        sc_bg = set(zip(toks, toks[1:]))
        ov = len(obs_bg & sc_bg)
        ranked.append(
            {
                "script_path": str(p.resolve()),
                "name": p.name,
                "line_count": len(parsed),
                "word_count": len(toks),
                "script_bigram_recall": round(ov / max(len(sc_bg), 1), 4),
                "spoken_bigram_recall": round(ov / max(len(obs_bg), 1), 4),
            }
        )
    ranked.sort(key=lambda r: (r["spoken_bigram_recall"], r["script_bigram_recall"]), reverse=True)
    return ranked


def _ordered_token_similarity(target_tokens: list[str], cand_tokens: list[str]) -> float:
    """Compute ordered sequence similarity (0..100) immune to bag-of-words subset inflation."""
    if not target_tokens or not cand_tokens:
        return 0.0
    target_str = " ".join(target_tokens)
    cand_str = " ".join(cand_tokens)
    seq_ratio = float(fuzz.ratio(target_str, cand_str))

    ti = 0
    for tok in cand_tokens:
        if ti < len(target_tokens) and tok == target_tokens[ti]:
            ti += 1
    ordered_cov = 100.0 * (ti / len(target_tokens))
    return 0.5 * seq_ratio + 0.5 * ordered_cov


def _find_best_span_in_range(
    target_tokens: list[str],
    obs_tokens: list[str],
    pos_index: dict[str, list[int]],
    lo: int,
    hi: int,
) -> tuple[float, tuple[int, int] | None]:
    """Find highest-scoring ordered window for `target_tokens` inside `obs_tokens[lo:hi]`."""
    m = len(target_tokens)
    if m == 0 or hi <= lo:
        return -1.0, None
    win_len = max(m, int(round(m * 1.4)))

    # Use token inverted index for wide windows to keep alignment O(matches) on long scripts
    if hi - lo > 160:
        seed_starts: set[int] = set()
        # Pick up to 4 rarest tokens present in target_tokens to seed candidate start offsets
        ranked_toks = sorted(
            {t for t in target_tokens if t in pos_index},
            key=lambda t: len(pos_index[t]),
        )[:4]
        for tok in ranked_toks:
            for p in pos_index[tok]:
                if lo <= p < hi:
                    for back in range(0, min(m + 2, p - lo + 1)):
                        seed_starts.add(p - back)
        candidates = sorted(seed_starts)
    else:
        candidates = list(range(lo, hi))

    best_score = -1.0
    best_span: tuple[int, int] | None = None
    for i in candidates:
        j = min(hi, i + win_len)
        if j <= i:
            continue
        cand_toks = [t for t in obs_tokens[i:j] if t]
        if not cand_toks:
            continue
        score = _ordered_token_similarity(target_tokens, cand_toks)
        if score > best_score:
            best_score = score
            best_span = (i, j)
    return best_score, best_span


def _chain_monotonic_anchors(
    candidates: list[tuple[int, int, int, float]],
) -> dict[int, tuple[int, int, float]]:
    """Max-weight monotonic LIS over (line_idx, start, end, score) anchors."""
    if not candidates:
        return {}
    # Sort by script line_idx, then start position
    cands = sorted(candidates, key=lambda x: (x[0], x[1]))
    n = len(cands)
    dp = [c[3] for c in cands]
    prev = [-1] * n
    for i in range(n):
        li, si, _, sci = cands[i]
        for j in range(i):
            lj, _, ej, _ = cands[j]
            if lj < li and ej <= si + 2:
                cand_w = dp[j] + sci
                if cand_w > dp[i]:
                    dp[i] = cand_w
                    prev[i] = j
    best_idx = max(range(n), key=lambda i: dp[i])
    chosen: dict[int, tuple[int, int, float]] = {}
    cur = best_idx
    while cur != -1:
        li, si, ei, sci = cands[cur]
        chosen[li] = (si, ei, sci)
        cur = prev[cur]
    return chosen


def align_words_to_script(
    words: list[dict[str, Any]],
    script_lines: list[dict[str, Any]],
    min_line_score: float = 55.0,
) -> dict[str, Any]:
    """Align observed chronological ASR words monotonically against script lines.

    Uses two-pass global anchor chaining + bounded interval fill so unrecorded intros
    or mid-script rewrites never maroon the search cursor for subsequent lines.
    """
    obs_tokens = [normalize_token(w.get("raw_text", w.get("text", ""))) for w in words]
    n_obs = len(obs_tokens)
    pos_index: dict[str, list[int]] = defaultdict(list)
    for idx, tok in enumerate(obs_tokens):
        if tok:
            pos_index[tok].append(idx)

    active_lines = [ln for ln in script_lines if ln.get("tokens")]
    anchor_thresh = max(float(min_line_score), 68.0)

    # Pass 1: find strong global anchor candidates across the full observation window
    anchor_cands: list[tuple[int, int, int, float]] = []
    for li, line in enumerate(active_lines):
        score, span = _find_best_span_in_range(line["tokens"], obs_tokens, pos_index, 0, n_obs)
        if span is not None and score >= anchor_thresh:
            anchor_cands.append((li, span[0], span[1], score))

    anchors = _chain_monotonic_anchors(anchor_cands)

    # Pass 2: fill non-anchor lines strictly within bounding matched anchors
    anchor_indices = sorted(anchors.keys())
    results: list[tuple[float, tuple[int, int] | None, bool]] = [(-1.0, None, False)] * len(active_lines)
    for li in anchor_indices:
        si, ei, sci = anchors[li]
        results[li] = (sci, (si, ei), True)

    segments: list[tuple[int, int, int, int]] = []
    if not anchor_indices:
        segments.append((0, len(active_lines), 0, n_obs))
    else:
        first_a = anchor_indices[0]
        if first_a > 0:
            segments.append((0, first_a, 0, anchors[first_a][0]))
        for idx in range(len(anchor_indices) - 1):
            a0, a1 = anchor_indices[idx], anchor_indices[idx + 1]
            if a1 - a0 > 1:
                segments.append((a0 + 1, a1, anchors[a0][1], anchors[a1][0]))
        last_a = anchor_indices[-1]
        if last_a + 1 < len(active_lines):
            segments.append((last_a + 1, len(active_lines), anchors[last_a][1], n_obs))

    for l_start, l_end, obs_lo, obs_hi in segments:
        cursor = obs_lo
        for li in range(l_start, l_end):
            search_lo = max(obs_lo, cursor - 10)
            score, span = _find_best_span_in_range(
                active_lines[li]["tokens"], obs_tokens, pos_index, search_lo, obs_hi
            )
            matched = score >= min_line_score and span is not None
            if matched and span is not None:
                cursor = max(cursor, span[1])
            results[li] = (score, span, matched)

    alignments: list[dict[str, Any]] = []
    for li, line in enumerate(active_lines):
        best_score, best_span, matched = results[li]
        alignments.append(
            {
                "line_no": line["line_no"],
                "script_text": line["text"],
                "matched": matched,
                "score": round(best_score, 2),
                "word_idx_start": best_span[0] if best_span else None,
                "word_idx_end": best_span[1] if best_span else None,
                "word_id_start": words[best_span[0]]["word_id"]
                if (best_span and best_span[0] < n_obs)
                else None,
                "word_id_end": words[best_span[1] - 1]["word_id"]
                if (best_span and best_span[1] - 1 < n_obs and best_span[1] > best_span[0])
                else None,
            }
        )

    matched_count = sum(1 for a in alignments if a["matched"])
    recall = (matched_count / len(alignments)) if alignments else 1.0
    return {
        "schema_version": SCHEMA_VERSION,
        "total_script_lines": len(alignments),
        "matched_lines": matched_count,
        "script_recall": round(recall, 4),
        "low_recall_flag": recall < 0.75,
        "alignments": alignments,
    }


def run_align(
    evidence_path: str | Path,
    script_path: str | Path,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Load speech_evidence.json and align against script_path."""
    evidence = read_json(evidence_path)
    words = evidence.get("words", [])
    script_lines = parse_script_lines(script_path)
    result = align_words_to_script(words, script_lines)
    result["script_path"] = str(Path(script_path).resolve())
    result["evidence_path"] = str(Path(evidence_path).resolve())
    if out_path is not None:
        write_json(out_path, result)
    return result
