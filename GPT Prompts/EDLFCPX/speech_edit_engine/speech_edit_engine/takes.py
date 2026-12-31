"""Retake candidate clustering, anomaly scanning, and decision application (§2)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz
from speech_edit_engine.timing import frame_pair, parse_rate
from speech_edit_engine.speech_review import explained

from speech_edit_engine.align import align_words_to_script, normalize_token, parse_script_lines
from speech_edit_engine.audio_utils import (
    compute_rms_envelope_5ms,
    compute_thresholds,
    detect_ghost_speech_islands,
)
from speech_edit_engine.schemas import SCHEMA_VERSION, compute_revision_fingerprint, read_json, write_json
from speech_edit_engine.timing import map_cutlist_record_intervals

FUNCTION_WORDS = {"a", "an", "the", "to", "in", "at", "and", "but", "for", "of", "he", "she", "it"}
DANGLING_STARTERS = {"maybe", "because", "so", "and", "now", "well", "if", "when", "but"}
HALLUCINATION_PHRASES = {
    "thank you",
    "thanks for watching",
    "thank you for watching",
    "to see the next video",
    "i'm going to take a look at this video",
    "i'm going to go back to the next video",
    "please subscribe",
    "subscribe",
    "ain't no",
}


def detect_hallucination_or_empty_take(
    take: dict[str, Any],
    words: list[dict[str, Any]] | None = None,
    sidecar_srt_size: int | None = None,
    script_anchor_hits: int | None = None,
) -> list[str]:
    """Detect empty-SRT, stacked zero-duration, outro-phrase, or unanchored micro-fragment hallucinations."""
    reasons: list[str] = []
    norm_text = str(take.get("norm_text", "")).strip()
    toks = norm_text.split()
    dur_sec = float(take.get("end_sec", 0.0)) - float(take.get("start_sec", 0.0))

    if sidecar_srt_size is not None and sidecar_srt_size == 0:
        reasons.append("empty_sidecar_srt")

    if norm_text in HALLUCINATION_PHRASES and (script_anchor_hits is None or script_anchor_hits == 0):
        reasons.append("unanchored_phrase_review")

    if words:
        zero_run = 0
        max_zero_run = 0
        for w in words:
            w_dur = float(w.get("end_sec", w.get("end", 0.0))) - float(w.get("start_sec", w.get("start", 0.0)))
            if w_dur <= 0.025:
                zero_run += 1
                max_zero_run = max(max_zero_run, zero_run)
            else:
                zero_run = 0
        if max_zero_run >= 3:
            reasons.append("stacked_zero_duration_words")

    if len(toks) < 4 and dur_sec < 1.0 and (script_anchor_hits is None or script_anchor_hits == 0):
        reasons.append("unanchored_micro_fragment")

    return reasons


def detect_tail_to_head_overlaps(
    takes: list[dict[str, Any]],
    min_overlap_words: int = 4,
    window_words: int = 100,
    script_text_norm: str | None = None,
) -> list[dict[str, Any]]:
    """Detect both multi-word restarted sentences (4..30w) and unscripted k=1 boundary stutters."""
    overlaps: list[dict[str, Any]] = []
    for i in range(len(takes) - 1):
        a_toks = str(takes[i].get("norm_text", "")).split()
        b_toks = str(takes[i + 1].get("norm_text", "")).split()
        if not a_toks or not b_toks:
            continue
        tail_a = a_toks[-window_words:]
        head_b = b_toks[:window_words]

        best_len = 0
        best_phrase = ""
        for ai in range(len(tail_a)):
            for bi in range(len(head_b)):
                span = 0
                while (
                    ai + span < len(tail_a)
                    and bi + span < len(head_b)
                    and tail_a[ai + span] == head_b[bi + span]
                ):
                    span += 1
                if span > best_len:
                    best_len = span
                    best_phrase = " ".join(tail_a[ai : ai + span])

        if best_len >= min_overlap_words:
            overlaps.append(
                {
                    "type": "multi_word_tail_to_head_repeat",
                    "take_id": takes[i]["take_id"],
                    "next_take_id": takes[i + 1]["take_id"],
                    "overlap_words": best_len,
                    "phrase": best_phrase,
                }
            )
        elif a_toks[-1] == b_toks[0]:
            doubled = f"{a_toks[-1]} {b_toks[0]}"
            if script_text_norm is None or doubled not in script_text_norm:
                overlaps.append(
                    {
                        "type": "boundary_word_stutter",
                        "take_id": takes[i]["take_id"],
                        "next_take_id": takes[i + 1]["take_id"],
                        "overlap_words": 1,
                        "phrase": a_toks[-1],
                    }
                )
    return overlaps


def detect_paragraph_repeats(
    takes: list[dict[str, Any]],
    *,
    min_ngram: int = 5,
    max_take_gap: int = 30,
    min_shared_ngrams: int = 2,
) -> list[dict[str, Any]]:
    """Detect multi-take / full-paragraph restarts separated by more than a single take boundary.

    Adjacent tail-to-head checks miss restarts where an entire paragraph (several takes)
    is redone cleanly in the next clip or later block. This indexes normalized word n-grams
    across takes within `max_take_gap` and groups contiguous repeated spans.
    """
    from collections import defaultdict

    gram_hits: dict[tuple[str, ...], list[tuple[int, int]]] = defaultdict(list)
    take_grams: list[list[tuple[str, ...]]] = []
    for idx, tk in enumerate(takes):
        toks = str(tk.get("norm_text", "")).split()
        grams = [tuple(toks[k : k + min_ngram]) for k in range(max(0, len(toks) - min_ngram + 1))]
        take_grams.append(grams)
        seen_in_take: set[tuple[str, ...]] = set()
        for pos, g in enumerate(grams):
            if g not in seen_in_take:
                seen_in_take.add(g)
                gram_hits[g].append((idx, pos))

    pair_counts: dict[tuple[int, int], list[str]] = defaultdict(list)
    for g, occs in gram_hits.items():
        if len(occs) < 2:
            continue
        phrase = " ".join(g)
        for a in range(len(occs)):
            i1, _ = occs[a]
            for b in range(a + 1, len(occs)):
                i2, _ = occs[b]
                if i1 == i2:
                    continue
                gap = i2 - i1
                if 1 <= gap <= max_take_gap:
                    pair_counts[(i1, i2)].append(phrase)

    # Keep pairs that meet shared n-gram threshold (or single >= 6-word anchor inside a matched span)
    matched_pairs = sorted(
        (i1, i2, phrases)
        for (i1, i2), phrases in pair_counts.items()
        if len(phrases) >= min_shared_ngrams
    )
    if not matched_pairs:
        return []

    # Merge contiguous/near-contiguous repeated take pairs into paragraph restart blocks
    groups: list[dict[str, Any]] = []
    for i1, i2, phrases in matched_pairs:
        placed = False
        for grp in groups:
            if (
                i1 <= grp["first_max"] + 3
                and i1 >= grp["first_min"] - 1
                and i2 <= grp["repeat_max"] + 3
                and i2 >= grp["repeat_min"] - 1
            ):
                grp["first_min"] = min(grp["first_min"], i1)
                grp["first_max"] = max(grp["first_max"], i1)
                grp["repeat_min"] = min(grp["repeat_min"], i2)
                grp["repeat_max"] = max(grp["repeat_max"], i2)
                grp["shared_ngrams"] += len(phrases)
                placed = True
                break
        if not placed:
            groups.append(
                {
                    "first_min": i1,
                    "first_max": i1,
                    "repeat_min": i2,
                    "repeat_max": i2,
                    "shared_ngrams": len(phrases),
                    "sample_phrase": phrases[0],
                }
            )

    results: list[dict[str, Any]] = []
    for grp in groups:
        # Exclude trivial overlap where spans literally intersect or are just 1 adjacent pair
        if grp["first_max"] >= grp["repeat_min"]:
            continue
        first_ids = [takes[k]["take_id"] for k in range(grp["first_min"], grp["first_max"] + 1)]
        repeat_ids = [takes[k]["take_id"] for k in range(grp["repeat_min"], grp["repeat_max"] + 1)]
        if len(first_ids) == 1 and len(repeat_ids) == 1 and grp["repeat_min"] - grp["first_max"] == 1:
            continue
        results.append(
            {
                "type": "multi_take_paragraph_repeat",
                "first_span_take_ids": first_ids,
                "repeat_span_take_ids": repeat_ids,
                "shared_ngrams": grp["shared_ngrams"],
                "sample_phrase": grp["sample_phrase"],
            }
        )
    return results


def validate_monotonic_source_order(
    takes: list[dict[str, Any]],
    allowed_pickup_sources: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Flag short takes teleported backwards out of chronological source_id order."""
    allowed = allowed_pickup_sources or set()
    anomalies: list[dict[str, Any]] = []
    max_source_id: str | None = None

    for idx, tk in enumerate(takes):
        src_id = str(tk.get("source_id", ""))
        if not src_id or src_id in allowed:
            continue
        if max_source_id is not None and src_id < max_source_id:
            anomalies.append(
                {
                    "type": "non_monotonic_source_order",
                    "take_id": tk.get("take_id"),
                    "index": idx,
                    "source_id": src_id,
                    "previous_max_source_id": max_source_id,
                    "word_count": tk.get("word_count", 0),
                }
            )
        else:
            max_source_id = src_id
    return anomalies


def _parse_srt_words(srt_paths: list[str | Path]) -> list[dict[str, Any]]:
    """Parse raw sidecar SRTs into timestamped word tokens for 15s-window cross-diff."""
    entries: list[dict[str, Any]] = []
    ts_re = re.compile(r"(\d\d):(\d\d):(\d\d)[,\.](\d\d\d)\s*-->\s*(\d\d):(\d\d):(\d\d)[,\.](\d\d\d)")

    def _to_sec(h: str, m: str, s: str, ms: str) -> float:
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

    for sp in srt_paths:
        p = Path(sp)
        if not p.exists():
            continue
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        cur_start = 0.0
        cur_end = 0.0
        for line in lines:
            m = ts_re.search(line)
            if m:
                cur_start = _to_sec(m.group(1), m.group(2), m.group(3), m.group(4))
                cur_end = _to_sec(m.group(5), m.group(6), m.group(7), m.group(8))
                continue
            stripped = line.strip()
            if not stripped or stripped.isdigit():
                continue
            entries.append(
                {
                    "srt_file": p.name,
                    "start_sec": cur_start,
                    "end_sec": cur_end,
                    "text": stripped,
                    "tokens": [normalize_token(t) for t in stripped.split() if normalize_token(t)],
                }
            )
    return entries


def _segment_words_into_takes(
    words: list[dict[str, Any]],
    pause_split_sec: float = 0.35,
) -> list[dict[str, Any]]:
    """Group chronological words into candidate takes across all recordings."""
    if not words:
        return []

    takes: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = [words[0]]

    for w in words[1:]:
        prev = cur[-1]
        same_source = w["source_id"] == prev["source_id"]
        gap = float(w["start_sec"]) - float(prev["end_sec"])
        prev_raw = prev.get("raw_text", "").strip()
        sentence_end = prev_raw.endswith((".", "?", "!"))

        if (not same_source) or (gap >= pause_split_sec) or (sentence_end and gap >= 0.12):
            takes.append(_build_take_dict(len(takes) + 1, cur))
            cur = [w]
        else:
            cur.append(w)

    if cur:
        takes.append(_build_take_dict(len(takes) + 1, cur))
    return takes


def _build_take_dict(idx: int, words: list[dict[str, Any]]) -> dict[str, Any]:
    raw_text = " ".join(w["raw_text"] for w in words).strip()
    norm_tokens = [w.get("normalized_text", normalize_token(w["raw_text"])) for w in words]
    norm_tokens = [t for t in norm_tokens if t]

    stretched_words: list[dict[str, Any]] = []
    for w in words:
        dur = float(w["end_sec"]) - float(w["start_sec"])
        norm = normalize_token(w["raw_text"])
        if dur > 1.25 or (norm in FUNCTION_WORDS and dur > 0.90):
            stretched_words.append(
                {
                    "word_id": w["word_id"],
                    "raw_text": w["raw_text"],
                    "duration_sec": round(dur, 4),
                }
            )

    return {
        "take_id": f"T_{idx:04d}",
        "source_id": words[0]["source_id"],
        "word_ids": [w["word_id"] for w in words],
        "word_count": len(words),
        "start_sec": words[0]["start_sec"],
        "end_sec": words[-1]["end_sec"],
        "src_in_frame": words[0]["src_in_frame"],
        "src_out_frame": words[-1]["src_out_frame"],
        "text": raw_text,
        "norm_text": " ".join(norm_tokens),
        "stretched_words": stretched_words,
        "ghost_islands": [],
        "sidecar_flags": [],
        "overlap_flags": [],
    }


def propose_takes(
    evidence_path: str | Path,
    script_path: str | Path | None = None,
    sidecar_srts: list[str | Path] | None = None,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Build take_candidates.json with retake clusters, anomaly scans, and script anchors."""
    evidence = read_json(evidence_path)
    words = evidence.get("words", [])
    takes = _segment_words_into_takes(words)

    # Ghost-speech island scan per take using fullband_wav if available
    ext_by_src = {e["source_id"]: e for e in evidence.get("extractions", [])}
    rms_cache: dict[str, tuple[Any, dict[str, float]]] = {}
    words_by_id = {w["word_id"]: w for w in words}

    for tk in takes:
        src_id = tk["source_id"]
        ext = ext_by_src.get(src_id)
        if ext and Path(ext["fullband_wav"]).exists():
            if src_id not in rms_cache:
                rms_db, _, _ = compute_rms_envelope_5ms(ext["fullband_wav"])
                rms_cache[src_id] = (rms_db, compute_thresholds(rms_db))
            rms_db, th = rms_cache[src_id]
            tk_words = [words_by_id[wid] for wid in tk["word_ids"] if wid in words_by_id]
            tk["ghost_islands"] = detect_ghost_speech_islands(
                rms_db,
                tk_words,
                float(tk["start_sec"]),
                float(tk["end_sec"]),
                th["th_core_db"],
            )

    # Cross-take prefix/phonetic retake clustering (<= 4-take window)
    clusters: list[dict[str, Any]] = []
    clustered_takes: set[str] = set()
    for i, tk in enumerate(takes):
        if tk["take_id"] in clustered_takes or not tk["norm_text"]:
            continue
        group = [tk["take_id"]]
        for j in range(i + 1, min(len(takes), i + 5)):
            cand = takes[j]
            if not cand["norm_text"]:
                continue
            # Check prefix or token similarity >= 70
            sim = fuzz.token_set_ratio(tk["norm_text"], cand["norm_text"])
            prefix_a = " ".join(tk["norm_text"].split()[:3])
            prefix_b = " ".join(cand["norm_text"].split()[:3])
            prefix_sim = fuzz.ratio(prefix_a, prefix_b) if prefix_a and prefix_b else 0.0
            if sim >= 70.0 or prefix_sim >= 70.0:
                group.append(cand["take_id"])
                clustered_takes.add(cand["take_id"])
        if len(group) > 1:
            clustered_takes.add(tk["take_id"])
            clusters.append(
                {
                    "cluster_id": f"R_{len(clusters) + 1:04d}",
                    "take_ids": group,
                    "reason_hint": "lexical_or_phonetic_overlap",
                }
            )

    # Tail-vs-head overlap & dangling-tail guard across adjacent takes
    for i in range(len(takes) - 1):
        a_toks = takes[i]["norm_text"].split()
        b_toks = takes[i + 1]["norm_text"].split()
        if not a_toks or not b_toks:
            continue
        tail_a = " ".join(a_toks[-4:])
        head_b = " ".join(b_toks[:4])
        if a_toks[-1] in DANGLING_STARTERS or a_toks[-1] == b_toks[0] or fuzz.ratio(tail_a, head_b) >= 70.0:
            takes[i]["overlap_flags"].append(
                {
                    "next_take_id": takes[i + 1]["take_id"],
                    "tail": tail_a,
                    "next_head": head_b,
                }
            )

    # Mandatory raw sidecar SRT 15s-window cross-diff
    sidecar_cross_diff: list[dict[str, Any]] = []
    if sidecar_srts:
        srt_entries = _parse_srt_words(sidecar_srts)
        if srt_entries and words:
            max_sec = max(float(words[-1]["end_sec"]), max(e["end_sec"] for e in srt_entries))
            win_start = 0.0
            while win_start < max_sec:
                win_end = win_start + 15.0
                srt_toks = [
                    t
                    for e in srt_entries
                    if e["end_sec"] >= win_start and e["start_sec"] <= win_end
                    for t in e["tokens"]
                ]
                wh_toks = [
                    normalize_token(w["raw_text"])
                    for w in words
                    if float(w["end_sec"]) >= win_start and float(w["start_sec"]) <= win_end
                ]
                extra = len(srt_toks) - len(wh_toks)
                if extra >= 3:
                    sidecar_cross_diff.append(
                        {
                            "window_start_sec": win_start,
                            "window_end_sec": win_end,
                            "srt_word_count": len(srt_toks),
                            "whisper_word_count": len(wh_toks),
                            "extra_srt_words": extra,
                            "flag": "whisper_deduplicated_retake_cluster",
                        }
                    )
                win_start += 15.0

    script_alignment = None
    script_diff_flags = None
    script_text_norm: str | None = None
    script_4grams: set[tuple[str, ...]] = set()
    if script_path and Path(script_path).exists():
        script_lines = parse_script_lines(script_path)
        script_alignment = align_words_to_script(words, script_lines)
        script_diff_flags = diff_words_against_script(words, script_path)
        stoks = [t for ln in script_lines for t in ln.get("tokens", [])]
        script_text_norm = " ".join(stoks)
        script_4grams = {tuple(stoks[i : i + 4]) for i in range(max(0, len(stoks) - 3))}

    hallucination_flags: list[dict[str, Any]] = []
    for tk in takes:
        tk_words = [words_by_id[wid] for wid in tk["word_ids"] if wid in words_by_id]
        toks = str(tk.get("norm_text", "")).split()
        anchor_hits = (
            sum(1 for j in range(max(0, len(toks) - 3)) if tuple(toks[j : j + 4]) in script_4grams)
            if script_4grams
            else None
        )
        reasons = detect_hallucination_or_empty_take(
            tk,
            words=tk_words,
            script_anchor_hits=anchor_hits,
        )
        if reasons:
            hallucination_flags.append({"take_id": tk["take_id"], "source_id": tk["source_id"], "reasons": reasons})

    tail_overlap_flags = detect_tail_to_head_overlaps(
        takes,
        min_overlap_words=4,
        window_words=100,
        script_text_norm=script_text_norm,
    )
    paragraph_repeat_flags = detect_paragraph_repeats(takes)
    for pf in paragraph_repeat_flags:
        combined = pf["first_span_take_ids"] + pf["repeat_span_take_ids"]
        if not any(set(combined).issubset(set(c["take_ids"])) for c in clusters):
            clusters.append(
                {
                    "cluster_id": f"R_{len(clusters) + 1:04d}",
                    "take_ids": combined,
                    "reason_hint": "multi_take_paragraph_repeat",
                    "sample_phrase": pf["sample_phrase"],
                }
            )
    order_anomalies = validate_monotonic_source_order(takes)

    candidates = {
        "schema_version": SCHEMA_VERSION,
        "evidence_path": str(Path(evidence_path).resolve()),
        "take_count": len(takes),
        "takes": takes,
        "retake_clusters": clusters,
        "sidecar_cross_diff": sidecar_cross_diff,
        "hallucination_flags": hallucination_flags,
        "tail_overlap_flags": tail_overlap_flags,
        "paragraph_repeat_flags": paragraph_repeat_flags,
        "order_anomalies": order_anomalies,
        "script_alignment": script_alignment,
        "script_diff_flags": script_diff_flags,
    }
    if out_path is not None:
        write_json(out_path, candidates)
    return candidates


def apply_decisions(
    candidates_path: str | Path,
    decisions_path: str | Path | None,
    evidence_path: str | Path,
    out_cutlist_path: str | Path,
    out_findings_path: str | Path | None = None,
    record_fps=None,
    output_fps=None,
    primary_source_id=None,
) -> dict[str, Any]:
    """Apply explicit take keep/reject decisions into a canonical mixed-rate cutlist."""
    candidates = read_json(candidates_path)
    evidence = read_json(evidence_path)
    takes = candidates.get("takes", [])
    sources_by_id = {s["source_id"]: s for s in evidence.get("sources", [])}
    words_by_id = {w["word_id"]: w for w in evidence.get("words", [])}

    keep_ids: set[str] = set()
    reject_ids: set[str] = set()
    reasons: dict[str, str] = {}
    annotations = {}
    trims: dict[str, dict[str, Any]] = {}
    exclude_words_by_take: dict[str, set[str]] = {}
    caption_drop_by_take: dict[str, set[str]] = {}
    pending = []

    if decisions_path and Path(decisions_path).exists():
        dec = read_json(decisions_path)
        for item in dec if isinstance(dec, list) else dec.get("decisions", []):
            r = item.get("reason", "")
            for tid in item.get("keep_take_ids", []) + item.get("reject_take_ids", []):
                annotations[tid] = {k: item.get(k) for k in ("kind", "review_evidence")}
            for tid in item.get("keep_take_ids", []):
                keep_ids.add(tid)
                reasons[tid] = r
            for tid in item.get("reject_take_ids", []):
                reject_ids.add(tid)
                reasons[tid] = r
            if item.get("trim_take_id"):
                ttid = item["trim_take_id"]
                trims[ttid] = {
                    "after": item.get("trim_after_word_id"),
                    "before": item.get("trim_before_word_id"),
                    "reason": r,
                    "kind": item.get("kind"),
                    "review_evidence": item.get("review_evidence"),
                }
            target_tids = (
                ([item["take_id"]] if item.get("take_id") else [])
                + ([item["trim_take_id"]] if item.get("trim_take_id") else [])
                + list(item.get("keep_take_ids", []))
            )
            if item.get("exclude_word_ids"):
                for ttid in target_tids:
                    exclude_words_by_take.setdefault(ttid, set()).update(item["exclude_word_ids"])
                    reasons.setdefault(ttid, r)
            if item.get("caption_drop_word_ids"):
                for ttid in target_tids:
                    caption_drop_by_take.setdefault(ttid, set()).update(item["caption_drop_word_ids"])

    unknown = (
        keep_ids | reject_ids | set(trims.keys()) | set(exclude_words_by_take.keys()) | set(caption_drop_by_take.keys())
    ) - {t["take_id"] for t in takes}
    if unknown:
        raise ValueError(f"Unknown take IDs: {sorted(unknown)}")
    events_raw: list[dict[str, Any]] = []
    rejected_events: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []

    for tk in takes:
        tid = tk["take_id"]
        annotation = {k: annotations.get(tid, {}).get(k) or tk.get(k) for k in ("kind", "review_evidence")}
        if tid in reject_ids and (tid in keep_ids or not explained(dict(tk, **annotation, reason=reasons.get(tid)))):
            pending.append(dict(take_id=tid, source_id=tk["source_id"], src_in=tk["src_in_frame"],
                                src_out=tk["src_out_frame"], text=tk["text"],
                                reason="Retained pending review of conflicting or unsupported rejection"))
            reject_ids.discard(tid)
            keep_ids.discard(tid)
        if tid in reject_ids and tid not in keep_ids:
            rejected_events.append(
                {
                    "take_id": tid,
                    "source_id": tk["source_id"],
                    "src_in": tk["src_in_frame"],
                    "src_out": tk["src_out_frame"],
                    "text": tk["text"],
                    **annotation,
                    "reason": reasons.get(tid, "rejected_take"),
                }
            )
            continue

        # Never silently delete unexplained speech: keep undecided takes and flag for review
        src = sources_by_id.get(tk["source_id"], {})
        v_info = src.get("video", {})
        rec_audio = src.get("recommended_vocal_input") or {}
        if not (v_info.get("src_rate_num") and v_info.get("src_rate_den")):
            raise ValueError("Verified source rate required for rate-aware edits")
        src_rate = f"{v_info['src_rate_num']}/{v_info['src_rate_den']}"

        if tid not in keep_ids:
            if not pending or pending[-1]["take_id"] != tid:
                pending.append(dict(take_id=tid, source_id=tk["source_id"], src_in=tk["src_in_frame"],
                                    src_out=tk["src_out_frame"], text=tk["text"], reason="Undecided take retained"))
            findings.append(
                {
                    "finding_id": f"F_{len(findings) + 1:04d}",
                    "disposition": "listening_pending",
                    "cue": tid,
                    "source_id": tk["source_id"],
                    "src_in": tk["src_in_frame"],
                    "src_out": tk["src_out_frame"],
                    "evidence": "undecided_take_retained_by_default",
                }
            )

        if tk.get("stretched_words") or tk.get("ghost_islands") or tk.get("overlap_flags"):
            findings.append(
                {
                    "finding_id": f"F_{len(findings) + 1:04d}",
                    "disposition": "listening_pending",
                    "cue": tid,
                    "source_id": tk["source_id"],
                    "src_in": tk["src_in_frame"],
                    "src_out": tk["src_out_frame"],
                    "evidence": {
                        "stretched_words": tk.get("stretched_words"),
                        "ghost_islands": tk.get("ghost_islands"),
                        "overlap_flags": tk.get("overlap_flags"),
                    },
                }
            )

        ev_words = [words_by_id[wid] for wid in tk["word_ids"] if wid in words_by_id]
        ev_src_in = int(tk["src_in_frame"])
        ev_src_out = int(tk["src_out_frame"])
        ev_text = tk["text"]
        ev_word_ids = list(tk["word_ids"])
        if tid in trims and ev_words:
            tr_info = trims[tid]
            kept_words = list(ev_words)
            dropped_words: list[dict[str, Any]] = []
            if tr_info.get("before"):
                b_idx = next((i for i, w in enumerate(kept_words) if w["word_id"] == tr_info["before"]), None)
                if b_idx is not None:
                    dropped_words.extend(kept_words[:b_idx])
                    kept_words = kept_words[b_idx:]
            if tr_info.get("after"):
                a_idx = next((i for i, w in enumerate(kept_words) if w["word_id"] == tr_info["after"]), None)
                if a_idx is not None:
                    dropped_words.extend(kept_words[a_idx + 1 :])
                    kept_words = kept_words[: a_idx + 1]
            if dropped_words and kept_words:
                rejected_events.append(
                    {
                        "take_id": f"{tid}_TRIM",
                        "source_id": tk["source_id"],
                        "src_in": int(dropped_words[0]["src_in_frame"]),
                        "src_out": int(dropped_words[-1]["src_out_frame"]),
                        "text": " ".join(w["raw_text"] for w in dropped_words),
                        "kind": tr_info.get("kind"),
                        "review_evidence": tr_info.get("review_evidence"),
                        "reason": tr_info.get("reason", "partial_take_trim"),
                    }
                )
                ev_words = kept_words
                ev_word_ids = [w["word_id"] for w in kept_words]
                ev_src_in = int(kept_words[0]["src_in_frame"])
                ev_src_out = int(kept_words[-1]["src_out_frame"])
                ev_text = " ".join(w["raw_text"] for w in kept_words)
        if tid in caption_drop_by_take and ev_words:
            drop_set = caption_drop_by_take[tid]
            ev_words = [w for w in ev_words if w["word_id"] not in drop_set]
            ev_word_ids = [w["word_id"] for w in ev_words]
            ev_text = " ".join(w["raw_text"] for w in ev_words)

        sub_spans: list[tuple[list[dict[str, Any]], int, int, str, list[str]]] = []
        if tid in exclude_words_by_take and ev_words:
            ex_set = exclude_words_by_take[tid]
            cur_seg: list[dict[str, Any]] = []
            for w in ev_words:
                if w["word_id"] in ex_set:
                    if cur_seg:
                        sub_spans.append((
                            cur_seg,
                            int(cur_seg[0]["src_in_frame"]),
                            int(cur_seg[-1]["src_out_frame"]),
                            " ".join(x["raw_text"] for x in cur_seg),
                            [x["word_id"] for x in cur_seg],
                        ))
                        cur_seg = []
                    rejected_events.append(
                        {
                            "take_id": f"{tid}_EX_{w['word_id']}",
                            "source_id": tk["source_id"],
                            "src_in": int(w["src_in_frame"]),
                            "src_out": int(w["src_out_frame"]),
                            "text": w["raw_text"],
                            **annotation,
                            "reason": reasons.get(tid, "excluded_stumble_word"),
                        }
                    )
                else:
                    cur_seg.append(w)
            if cur_seg:
                sub_spans.append((
                    cur_seg,
                    int(cur_seg[0]["src_in_frame"]),
                    int(cur_seg[-1]["src_out_frame"]),
                    " ".join(x["raw_text"] for x in cur_seg),
                    [x["word_id"] for x in cur_seg],
                ))
        else:
            sub_spans.append((ev_words, ev_src_in, ev_src_out, ev_text, ev_word_ids))

        for seg_words, seg_in, seg_out, seg_text, seg_wids in sub_spans:
            events_raw.append(
                {
                    "event_id": f"EV_{len(events_raw) + 1:04d}",
                    "take_id": tid,
                    "source_id": tk["source_id"],
                    "source_path": src.get("path"),
                    "src_in": seg_in,
                    "src_out": seg_out,
                    "total_src_frames": v_info.get("total_src_frames"),
                    "src_rate": src_rate,
                    "playback_speed": "1",
                    "a5_stream_ordinal": rec_audio.get("stream_ordinal", 0),
                    "a5_channel": rec_audio.get("channel_in_stream", 0),
                    "a5_embedded_channel": rec_audio.get("embedded_resolve_channel", 1),
                    "a6_channel": None,
                    "text": seg_text,
                    "word_ids": seg_wids,
                    "words": seg_words,
                    **annotation,
                    "reason": "retained pending review" if tid not in keep_ids else reasons.get(tid, "kept"),
                }
            )

    # Only retained presenter events participate. Dict order breaks ties by first appearance.
    seconds = {}
    for event in events_raw:
        sid = event["source_id"]
        duration = (event["src_out"] - event["src_in"]) / parse_rate(event["src_rate"])
        seconds[sid] = seconds.get(sid, 0) + duration
    if not seconds:
        raise ValueError("No retained A-roll to assemble")
    if primary_source_id is None:
        primary_source_id = evidence.get("primary_source_id")
    if primary_source_id is None:
        primary_source_id = max(seconds, key=seconds.get)
    if primary_source_id not in seconds:
        raise ValueError("Primary source must be a retained A-roll source")
    primary = parse_rate(next(e["src_rate"] for e in events_raw if e["source_id"] == primary_source_id))
    record = primary if record_fps is None else parse_rate(record_fps)
    output = primary if output_fps is None else parse_rate(output_fps)
    mapped_events = map_cutlist_record_intervals(events_raw, record)
    cutlist: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "primary_source_id": primary_source_id,
        "primary_fps": frame_pair(primary),
        "record_fps": frame_pair(record),
        "output_fps": frame_pair(output),
        "timing_version": 2,
        "sources": evidence.get("sources", []),
        "extractions": evidence.get("extractions", []),
        "events": mapped_events,
        "rejected_takes": rejected_events,
        "speech_review_pending": pending,
        "speech_inventory": [{key: w[key] for key in ("source_id", "word_id", "src_in_frame", "src_out_frame", "raw_text")}
                             for w in evidence.get("words", [])],
    }
    cutlist["revision_fingerprint"] = compute_revision_fingerprint(cutlist)
    write_json(out_cutlist_path, cutlist)

    if out_findings_path is not None:
        write_json(
            out_findings_path,
            {
                "schema_version": SCHEMA_VERSION,
                "revision_fingerprint": cutlist["revision_fingerprint"],
                "findings": findings,
            },
        )
    return cutlist


def scan_repeated_ngrams(
    words: list[dict[str, Any]],
    *,
    n: int = 3,
    max_word_dist: int = 20,
    record_fps: float = 60.0,
) -> list[dict[str, Any]]:
    """Detect nearby repeated n-grams in edited_words to catch mixed-take tails and stumbles."""
    toks = [normalize_token(w.get("raw_text", w.get("word", ""))) for w in words]
    hits: list[dict[str, Any]] = []
    for i in range(len(toks) - n + 1):
        gram = tuple(toks[i : i + n])
        if "" in gram:
            continue
        for j in range(i + 1, min(len(toks) - n + 1, i + max_word_dist)):
            if tuple(toks[j : j + n]) == gram:
                hits.append(
                    {
                        "ngram": " ".join(gram),
                        "start_sec": round(float(words[i]["rec_in"]) / float(record_fps), 2),
                        "repeat_sec": round(float(words[j]["rec_in"]) / float(record_fps), 2),
                        "span": " ".join(w.get("raw_text", w.get("word", "")) for w in words[i : j + n + 1]),
                    }
                )
                break
    return hits


def scan_wide_repeated_ngrams(
    words: list[dict[str, Any]],
    *,
    n: int = 6,
    min_sep_sec: float = 2.0,
    record_fps: float = 60.0,
) -> list[dict[str, Any]]:
    """Detect repeated n-grams separated by arbitrary distance across the entire edited timeline."""
    from collections import defaultdict

    toks: list[tuple[str, float]] = []
    for w in words:
        tok = normalize_token(str(w.get("raw_text", w.get("word", ""))))
        if not tok:
            continue
        if "rec_start_sec" in w:
            t_sec = float(w["rec_start_sec"])
        elif "rec_in" in w:
            t_sec = float(w["rec_in"]) / float(record_fps)
        else:
            t_sec = float(w.get("start_sec", 0.0))
        toks.append((tok, t_sec))

    if len(toks) < n:
        return []

    seen: dict[tuple[str, ...], list[float]] = defaultdict(list)
    for i in range(len(toks) - n + 1):
        gram = tuple(toks[j][0] for j in range(i, i + n))
        seen[gram].append(toks[i][1])

    raw_hits: list[tuple[float, float, str]] = []
    for gram, times in seen.items():
        if len(times) < 2:
            continue
        phrase = " ".join(gram)
        for a in range(len(times)):
            for b in range(a + 1, len(times)):
                if times[b] - times[a] >= min_sep_sec:
                    raw_hits.append((times[a], times[b], phrase))

    raw_hits.sort()
    merged: list[dict[str, Any]] = []
    for t1, t2, phrase in raw_hits:
        if merged and abs(t1 - merged[-1]["first_sec"]) < 8.0 and abs(t2 - merged[-1]["repeat_sec"]) < 8.0:
            merged[-1]["matching_ngrams"] += 1
        else:
            merged.append(
                {
                    "phrase": phrase,
                    "first_sec": round(t1, 2),
                    "repeat_sec": round(t2, 2),
                    "matching_ngrams": 1,
                }
            )
    return merged


def diff_words_against_script(
    words: list[dict[str, Any]],
    script_path: str | Path,
    *,
    record_fps: float = 60.0,
) -> dict[str, Any]:
    """Compare monotonic spoken/edited words against a script via SequenceMatcher to flag insertions and drops."""
    import difflib
    from speech_edit_engine.speech_review import CTA

    p = Path(script_path)
    if not p.exists():
        return {"unscripted_insertions": [], "dropped_script_spans": []}

    script_lines = parse_script_lines(p)
    script_raw: list[str] = []
    script_norm: list[str] = []
    for ln in script_lines:
        for tok in ln.get("text", "").split():
            nt = normalize_token(tok)
            if nt:
                script_raw.append(tok)
                script_norm.append(nt)

    spoken_items: list[tuple[str, str, dict[str, Any]]] = []
    for w in words:
        raw = str(w.get("raw_text", w.get("word", "")))
        for tok in raw.split():
            nt = normalize_token(tok)
            if nt:
                spoken_items.append((tok, nt, w))
    spoken_norm = [x[1] for x in spoken_items]

    sm = difflib.SequenceMatcher(None, script_norm, spoken_norm, autojunk=False)
    unscripted_insertions: list[dict[str, Any]] = []
    dropped_script_spans: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        s_len = i2 - i1
        e_len = j2 - j1
        s_text = " ".join(script_raw[i1:i2])
        e_text = " ".join(spoken_items[k][0] for k in range(j1, j2))
        w_ref = spoken_items[min(j1, len(spoken_items) - 1)][2] if spoken_items else {}
        t_sec = (
            float(w_ref["rec_start_sec"])
            if "rec_start_sec" in w_ref
            else (
                float(w_ref["rec_in"]) / float(record_fps)
                if "rec_in" in w_ref
                else float(w_ref.get("start_sec", 0.0))
            )
        )

        if tag in ("insert", "replace") and e_len > 0:
            if CTA.search(e_text):
                continue
            sim = difflib.SequenceMatcher(
                None, " ".join(script_norm[i1:i2]), " ".join(spoken_norm[j1:j2])
            ).ratio() if s_len > 0 else 0.0
            is_adj_dup = False
            if e_len == 1 and j1 > 0 and spoken_norm[j1] == spoken_norm[j1 - 1]:
                is_adj_dup = True
            if e_len == 1 and j2 < len(spoken_norm) and spoken_norm[j1] == spoken_norm[j2]:
                is_adj_dup = True

            is_insert_flag = (
                (tag == "insert" and (e_len >= 2 or is_adj_dup))
                or (tag == "replace" and (e_len - s_len >= 2 or (sim < 0.45 and e_len >= 2)))
            )
            if is_insert_flag:
                unscripted_insertions.append(
                    {
                        "kind": tag,
                        "start_sec": round(t_sec, 2),
                        "spoken_word_count": e_len,
                        "script_word_count": s_len,
                        "spoken_text": e_text,
                        "script_text": s_text,
                        "word_ids": [spoken_items[k][2].get("word_id") for k in range(j1, j2)],
                    }
                )

        sim_drop = (
            difflib.SequenceMatcher(None, " ".join(script_norm[i1:i2]), " ".join(spoken_norm[j1:j2])).ratio()
            if tag == "replace" and s_len > 0 and e_len > 0
            else 0.0
        )
        if (tag == "delete" and s_len >= 4) or (
            tag == "replace" and s_len >= 5 and (e_len <= 1 or (s_len - e_len >= 5 and sim_drop < 0.25))
        ):
            dropped_script_spans.append(
                {
                    "kind": tag,
                    "around_sec": round(t_sec, 2),
                    "script_word_count": s_len,
                    "spoken_word_count": e_len,
                    "script_text": s_text,
                    "spoken_text": e_text,
                }
            )

    return {
        "unscripted_insertions": unscripted_insertions,
        "dropped_script_spans": dropped_script_spans,
    }


def check_rejected_word_bleed(cutlist: dict[str, Any]) -> dict[str, Any]:
    """Detect any non-kept word from speech_inventory overlapping retained [src_in, src_out) event handles."""
    events = cutlist.get("events", [])
    inventory = cutlist.get("speech_inventory", [])
    if not events or not inventory:
        return {"bleed_overlaps": [], "tight_margins": []}

    kept_wids: set[str] = set()
    for ev in events:
        for wid in ev.get("word_ids", []):
            kept_wids.add(wid)

    inv_by_src: dict[str, list[dict[str, Any]]] = {}
    for w in inventory:
        inv_by_src.setdefault(w["source_id"], []).append(w)

    bleed_overlaps: list[dict[str, Any]] = []
    tight_margins: list[dict[str, Any]] = []

    for ev in events:
        sid = ev["source_id"]
        si = int(ev["src_in"])
        so = int(ev["src_out"])
        fps = float(parse_rate(ev.get("src_rate", "24000/1001")))
        guard = max(2, int(2 * fps / 24 + 0.5))
        for w in inv_by_src.get(sid, []):
            wid = w["word_id"]
            if wid in kept_wids:
                continue
            wsi = int(w["src_in_frame"])
            wso = int(w["src_out_frame"])
            if wso - wsi <= 1:
                continue
            ov = min(so, wso) - max(si, wsi)
            if ov > 0:
                bleed_overlaps.append(
                    {
                        "event_id": ev["event_id"],
                        "source_id": sid,
                        "word_id": wid,
                        "raw_text": w.get("raw_text", ""),
                        "overlap_frames": ov,
                    }
                )
            elif 0 <= (wsi - so) < guard or 0 <= (si - wso) < guard:
                tight_margins.append(
                    {
                        "event_id": ev["event_id"],
                        "source_id": sid,
                        "word_id": wid,
                        "raw_text": w.get("raw_text", ""),
                        "margin_frames": min(abs(wsi - so), abs(si - wso)),
                    }
                )

    return {
        "bleed_overlaps": bleed_overlaps,
        "tight_margins": tight_margins,
    }
