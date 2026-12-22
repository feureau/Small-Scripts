"""Compare the original speech evidence to final source ranges, including trims."""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

CTA = re.compile(r"\b(?:thanks? for watching|thank you for watching|subscribe|see you in the next video|to see the next video)\b", re.I)


def protected(take):
    return bool(CTA.search(take.get("text", "")) or take.get("kind") in ("adlib", "outro", "aside"))


def explained(take):
    reason = str(take.get("reason") or "").strip().lower()
    if reason in ("", "rejected_take", "unscripted", "not in script", "off script", "off-script", "script mismatch", "no script match", "missing script anchor"):
        return False
    return not protected(take) or bool(str(take.get("review_evidence") or "").strip())


def review(cut):
    events = cut.get("events", [])
    rejected = cut.get("rejected_takes", [])
    excluded = [dict(r, status="explained" if explained(r) else "review") for r in rejected]
    kept = [e for e in events if protected(e)]
    boundaries = defaultdict(list)
    for item in events + rejected:
        boundaries[item["source_id"]].append((item["src_in"], item["src_out"]))
    for word in cut.get("speech_inventory", []):
        sid, lo, hi = word["source_id"], word["src_in_frame"], word["src_out_frame"]
        if any(start <= lo and hi <= end for start, end in boundaries[sid]):
            continue
        excluded.append(dict(source_id=sid, src_in=lo, src_out=hi, text=word["raw_text"],
                             take_id=word["word_id"], reason="unaccounted or partially trimmed word", status="review"))
    for r in rejected:
        if any(e["source_id"] == r["source_id"] and e["src_in"] < r["src_out"]
               and e["src_out"] > r["src_in"] for e in events):
            excluded.append(dict(r, status="review", reason="Rejected span overlaps retained media"))
    pending = [r for r in excluded if r["status"] == "review"]
    pending.extend(cut.get("speech_review_pending", []))
    return excluded, kept, pending


def write_review(cut, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    excluded, kept, pending = review(cut)
    rev = cut.get("revision_fingerprint", "unknown")
    fields = ["take_id", "source_id", "src_in", "src_out", "text", "reason", "review_evidence", "status"]
    with (folder / "removed_speech_audit.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["revision", *fields], extrasaction="ignore")
        writer.writeheader()
        for row in excluded:
            writer.writerow(dict(row, revision=rev))
    (folder / "preserved_adlibs.json").write_text(json.dumps(dict(revision=rev, passages=[
        {key: e.get(key) for key in fields + ["kind", "rec_in", "rec_out"]} for e in kept
    ]), indent=2), encoding="utf-8")
    lines = ["# Speech review", "", f"Revision {rev}", ""]
    if not cut.get("speech_inventory"):
        lines.append("Original word inventory missing. Deletion coverage unverified.")
    lines.extend(f"- {r.get('source_id')} [{r.get('src_in')}, {r.get('src_out')}) {r.get('text')} ({r.get('reason')})" for r in pending)
    (folder / "ambiguous_takes.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder
