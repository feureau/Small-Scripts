"""Stage gates for V5 lock (Stage 2) and full pre-delivery sign-off (Stage 4)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from speech_edit_engine.align import rank_script_candidates
from speech_edit_engine.audit import check_structural_invariants
from speech_edit_engine.captions import check_rendered_captions
from speech_edit_engine.schemas import read_json
from speech_edit_engine.takes import (
    check_rejected_word_bleed,
    diff_words_against_script,
    scan_repeated_ngrams,
    scan_wide_repeated_ngrams,
)
from speech_edit_engine.timing import record_rate


def _find_first(folder: Path, pattern: str, *, exclude_substrs: tuple[str, ...] = ("_raw", ".pre_")) -> Path | None:
    if not folder.exists():
        return None
    for p in sorted(folder.glob(pattern)):
        if any(ex in p.name for ex in exclude_substrs):
            continue
        return p
    return None


def gate_project(
    project_dir: str | Path,
    *,
    stage: str = "v5",
    cutlist_path: str | Path | None = None,
    gfx_manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run deterministic + LLM-sign-off gates at `stage='v5'` or `stage='full'` (no hardcoded max-gap cap)."""
    if stage not in ("v5", "full"):
        raise ValueError(f"Unsupported stage '{stage}'; expected 'v5' or 'full'")

    proj = Path(project_dir)
    tr = proj / "03_Transcripts"
    docs = proj / "01_Docs"
    rend = proj / "06_Renders"

    cl_path = Path(cutlist_path) if cutlist_path else _find_first(tr, "*_cutlist.json")
    ew_path = tr / "edited_words.json"
    al_path = tr / "alignment.json"
    ef_path = tr / "edit_findings.json"
    cm_path = Path(gfx_manifest_path) if gfx_manifest_path else (proj / "05_GFX_Audio" / "motion_graphics" / "cues_manifest.json")

    failures: list[str] = []
    warnings: list[str] = []

    if not cl_path or not cl_path.exists():
        return {"ok": False, "stage": stage, "failures": ["Missing canonical *_cutlist.json"], "warnings": []}

    cutlist = read_json(cl_path)
    fp = cutlist.get("revision_fingerprint")
    fps = float(record_rate(cutlist)) if cutlist.get("record_fps") else 60.0

    # 1. Structural invariants
    inv = check_structural_invariants(cutlist)
    if inv:
        failures.append(f"Cutlist structural invariants failed: {len(inv)} issue(s)")

    # 2. edited_words.json revision sync
    if not ew_path.exists():
        failures.append("Missing 03_Transcripts/edited_words.json")
        ew = None
    else:
        ew = read_json(ew_path)
        if ew.get("revision_fingerprint") != fp:
            failures.append(f"edited_words.json fingerprint mismatch ({ew.get('revision_fingerprint')} != {fp})")

    # 3. Dual-horizon repeat check on edited_words
    ef = read_json(ef_path) if ef_path.exists() else {}
    approved_phrases = {str(x).lower() for x in ef.get("approved_repeats", [])}
    if ew is not None:
        wide_hits = [h for h in scan_wide_repeated_ngrams(ew.get("words", []), n=6, record_fps=fps) if h["phrase"] not in approved_phrases]
        if wide_hits:
            failures.append(f"Wide 6-gram repeats remain in edited_words.json: {wide_hits}")
        local_hits = [h for h in scan_repeated_ngrams(ew.get("words", []), n=3, max_word_dist=20, record_fps=fps) if h["ngram"] not in approved_phrases]
        if local_hits:
            warnings.append(f"Local 3-gram repeats in edited_words.json (verify intentional): {len(local_hits)}")
        ew_words = ew.get("words", [])
        stutters = []
        for i in range(len(ew_words) - 1):
            w0 = str(ew_words[i].get("raw_text", "")).lower().strip(".,?!'\"")
            w1 = str(ew_words[i + 1].get("raw_text", "")).lower().strip(".,?!'\"")
            if w0 and w0 == w1 and w0.isalpha():
                stutters.append(f"{w0} {w1}@{float(ew_words[i].get('rec_start_sec', 0)):.1f}s")
        if stutters:
            warnings.append(f"Immediate word stutters in edited_words.json (inspect/trim): {stutters[:12]}")
        clipped = [
            f"{w.get('event_id')}:{w.get('raw_text')}@{float(w.get('rec_start_sec', 0)):.2f}s"
            for w in ew_words
            if w.get("clipped")
        ]
        if clipped:
            warnings.append(f"Clipped words at event boundary in edited_words.json (check tail/head pad): {clipped[:16]}")
        by_ev_tail: dict[str, int] = {}
        for w in ew_words:
            eid = str(w.get("event_id", ""))
            ro = int(w.get("rec_out", 0))
            if ro > by_ev_tail.get(eid, -1):
                by_ev_tail[eid] = ro
        tight_tails = []
        for ev in cutlist.get("events", []):
            eid = str(ev.get("event_id", ""))
            if eid in by_ev_tail:
                margin = int(ev.get("rec_out", 0)) - by_ev_tail[eid]
                if margin < 3:
                    tight_tails.append(f"{eid}:{margin}f@{int(ev.get('rec_out', 0))/float(fps):.2f}s")
        if tight_tails:
            warnings.append(f"Tight event tail margins (<3f): {tight_tails[:16]}")

    # 4. Script alignment & candidate ranking check
    if al_path.exists():
        al = read_json(al_path)
        if al.get("low_recall_flag"):
            expl = ef.get("low_recall_explanation") or {}
            if expl.get("revision_fingerprint") != fp or not str(expl.get("reason", "")).strip():
                failures.append("alignment.json has low_recall_flag=True without revision-matched low_recall_explanation in edit_findings.json")
        txt_cands = sorted(docs.glob("*.txt")) if docs.exists() else []
        if ew is not None and len(txt_cands) > 1 and al.get("script_path"):
            ranked = rank_script_candidates(ew.get("words", []), txt_cands)
            chosen_name = Path(al["script_path"]).name
            chosen_row = next((r for r in ranked if r["name"] == chosen_name), None)
            if ranked and chosen_row and (ranked[0]["spoken_bigram_recall"] - chosen_row["spoken_bigram_recall"] > 0.15):
                failures.append(
                    f"Aligned script '{chosen_name}' ({chosen_row['spoken_bigram_recall']:.1%}) outscored by '{ranked[0]['name']}' ({ranked[0]['spoken_bigram_recall']:.1%})"
                )

    # 5. Mandatory active-session LLM full readthrough (§5b) sign-off
    llm_read = ef.get("llm_full_readthrough") or {}
    if llm_read.get("revision_fingerprint") != fp:
        failures.append("Missing or stale edit_findings.llm_full_readthrough sign-off for current revision (§5b)")
    unresolved = [f for f in ef.get("findings", []) if f.get("disposition") == "unresolved"]
    if unresolved:
        failures.append(f"{len(unresolved)} unresolved finding(s) in edit_findings.json")

    # 5b. Rejected-word boundary bleed & script-diff check
    bleed = check_rejected_word_bleed(cutlist)
    approved_bleed = set(ef.get("approved_bleed_word_ids", []))
    unapproved_bleed = [b for b in bleed["bleed_overlaps"] if b["word_id"] not in approved_bleed]
    if unapproved_bleed:
        failures.append(f"Rejected-word boundary bleed in cutlist: {unapproved_bleed}")

    if al_path.exists():
        al_obj = read_json(al_path)
        sp_str = al_obj.get("script_path")
        if sp_str and Path(sp_str).exists() and ew is not None:
            sdiff = diff_words_against_script(ew.get("words", []), sp_str, record_fps=fps)
            approved_div = {str(x).lower() for x in ef.get("approved_script_divergences", [])}
            def _is_approved(item: dict[str, Any]) -> bool:
                return (
                    str(item.get("spoken_text", "")).lower() in approved_div
                    or str(item.get("script_text", "")).lower() in approved_div
                )
            bad_drops = [d for d in sdiff["dropped_script_spans"] if not _is_approved(d)]
            bad_ins = [
                d for d in sdiff["unscripted_insertions"]
                if not _is_approved(d) and int(d.get("spoken_word_count", 0)) >= 3
            ]
            minor_ins = [
                d for d in sdiff["unscripted_insertions"]
                if not _is_approved(d) and int(d.get("spoken_word_count", 0)) < 3
            ]
            ew_words = ew.get("words", [])
            widx_by_id = {w.get("word_id"): i for i, w in enumerate(ew_words)}
            def _ctx(item: dict[str, Any]) -> dict[str, Any]:
                wids = item.get("word_ids") or []
                if not wids or wids[0] not in widx_by_id:
                    return item
                i0 = widx_by_id[wids[0]]
                i1 = widx_by_id.get(wids[-1], i0)
                ctx_txt = " ".join(str(w.get("raw_text", "")) for w in ew_words[max(0, i0 - 4):min(len(ew_words), i1 + 5)])
                return {**item, "context": ctx_txt}
            if bad_drops:
                failures.append(f"Dropped >=4w script span(s): {bad_drops}")
            if bad_ins:
                failures.append(f"Unapproved >=3w unscripted insertion(s): {[_ctx(d) for d in bad_ins]}")
            if minor_ins:
                warnings.append(f"Minor 1-2w script divergence(s): {len(minor_ins)}")

    # 6. Full stage checks (V9 manifest, LLM gap appraisal, rendered SRT captions)
    if stage == "full":
        if cm_path.exists():
            cm = read_json(cm_path)
            if cm.get("assembly_fingerprint") and cm["assembly_fingerprint"] != fp:
                failures.append(f"cues_manifest.json assembly_fingerprint mismatch ({cm['assembly_fingerprint']} != {fp})")
            cues = sorted([c for c in cm.get("cues", []) if not c.get("orphaned")], key=lambda c: int(c["rec_in"]))
            ov = [(cues[i]["id"], cues[i + 1]["id"]) for i in range(len(cues) - 1) if int(cues[i]["rec_out"]) > int(cues[i + 1]["rec_in"])]
            if ov:
                failures.append(f"Overlapping cues in cues_manifest.json: {ov}")
            missing_movs = [c["id"] for c in cues if not Path(c["output_file"]).exists()]
            if missing_movs:
                failures.append(f"Missing rendered .mov files: {missing_movs}")
            llm_gaps = ef.get("llm_gap_appraisal") or {}
            if llm_gaps.get("revision_fingerprint") != fp:
                failures.append("Missing or stale edit_findings.llm_gap_appraisal sign-off for current revision (run inspect-gfx-gaps)")

        if rend.exists() and ew is not None:
            for srt in sorted(rend.glob("*.srt")):
                if ".pre_" in srt.name:
                    continue
                cap = check_rendered_captions(srt, ew_path)
                if not cap["ok"]:
                    failures.append(f"Rendered caption drop in {srt.name}: {cap['dropped_spans']}")

    return {
        "ok": len(failures) == 0,
        "stage": stage,
        "revision_fingerprint": fp,
        "failures": failures,
        "warnings": warnings,
    }
