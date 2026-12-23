"""Monotonic sequence alignment of observed ASR words against reference monologue script (§2)."""

from __future__ import annotations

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


def align_words_to_script(
    words: list[dict[str, Any]],
    script_lines: list[dict[str, Any]],
    min_line_score: float = 55.0,
) -> dict[str, Any]:
    """Align observed chronological ASR words monotonically against script lines.

    The script is a soft narrative anchor, never a verbatim deletion filter.
    Uses ordered sequence similarity instead of bag-of-words token_set_ratio so
    missing lines cannot score 100% from scattered subset words.
    """
    obs_tokens = [normalize_token(w.get("raw_text", w.get("text", ""))) for w in words]
    n_obs = len(obs_tokens)
    alignments: list[dict[str, Any]] = []

    cursor = 0
    for line in script_lines:
        target_tokens = line["tokens"]
        if not target_tokens:
            continue
        m = len(target_tokens)
        win_len = max(m, int(round(m * 1.4)))

        best_score = -1.0
        best_span: tuple[int, int] | None = None

        # Search forward monotonically from cursor (with small lookback for restarts)
        search_start = max(0, cursor - 25)
        search_end = min(n_obs, search_start + max(80, win_len * 8))

        for i in range(search_start, search_end):
            j = min(n_obs, i + win_len)
            if j <= i:
                continue
            cand_toks = [t for t in obs_tokens[i:j] if t]
            if not cand_toks:
                continue
            score = _ordered_token_similarity(target_tokens, cand_toks)
            if score > best_score:
                best_score = score
                best_span = (i, j)

        matched = best_score >= min_line_score and best_span is not None
        if matched and best_span is not None:
            cursor = max(cursor, best_span[1])

        alignments.append(
            {
                "line_no": line["line_no"],
                "script_text": line["text"],
                "matched": matched,
                "score": round(best_score, 2),
                "word_idx_start": best_span[0] if best_span else None,
                "word_idx_end": best_span[1] if best_span else None,
                "word_id_start": words[best_span[0]]["word_id"] if (best_span and best_span[0] < n_obs) else None,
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
