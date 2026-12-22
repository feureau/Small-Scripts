"""Resolve-specific OTIO writer, offline preflight and presenter revision comparison."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit
import os
import tempfile
import opentimelineio as otio


def native(value):
    if value.lower().startswith("file:"):
        url = urlsplit(value)
        if url.query or url.fragment:
            raise ValueError("Ambiguous file URI: " + value)
        value = unquote(url.path, errors="strict")
        if url.netloc and url.netloc.lower() != "localhost":
            value = "//" + url.netloc + value
        elif os.name == "nt" and value[2:3] == ":":
            value = value[1:]
    p = Path(value)
    if not p.is_absolute() or not p.is_file() or p.suffix.lower() == ".lrf":
        raise ValueError("Missing, relative or proxy media: " + value)
    return str(p)


def validate(timeline, pool=None):
    paths = set()
    groups = {}
    count = 0
    for track in timeline.tracks:
        for clip in track.find_clips():
            count += 1
            ref = clip.media_reference
            if not isinstance(ref, otio.schema.ExternalReference):
                raise ValueError("Expected external media: " + clip.name)
            path = ref.target_url
            if path != native(path):
                raise ValueError("Expected literal native path: " + path)
            paths.add(path)
            r, available = clip.source_range, ref.available_range
            if not r or not available or r.duration.value <= 0 or (
                r.start_time.to_seconds() < available.start_time.to_seconds() - 1e-7
                or r.end_time_exclusive().to_seconds() > available.end_time_exclusive().to_seconds() + 1e-7
            ):
                raise ValueError("Invalid source bounds: " + path)
            group = clip.metadata.get("Resolve_OTIO", {}).get("Link Group ID")
            if group is not None:
                groups.setdefault(group, []).append((track.kind, clip.range_in_parent()))
    if not count:
        raise ValueError("No clips")
    for group, pairs in groups.items():
        if {kind for kind, _ in pairs} != {"Audio", "Video"} or any(r != pairs[0][1] for _, r in pairs):
            raise ValueError(f"Missing or misaligned link group {group}")
    if pool is not None and paths.difference(pool):
        raise ValueError(f"Missing exact Media Pool paths: {sorted(paths.difference(pool))}")
    return dict(clips=count, sources=sorted(paths), links=len(groups),
                pool_matched=pool is not None, resolve_playback="pending")


def write_resolve(timeline, output, pool=None):
    """Round-trip a copy before replacing an output. Keep original cue labels."""
    t = timeline.deepcopy()
    for c in t.find_clips():
        if not isinstance(c.media_reference, otio.schema.ExternalReference):
            raise ValueError("External media required")
        path = native(c.media_reference.target_url)
        c.media_reference.target_url = path
        if c.name != Path(path).name:
            c.metadata["original_clip_name"] = c.name
            c.name = Path(path).name
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".otio", delete=False) as f:
        tmp = Path(f.name)
    try:
        otio.adapters.write_to_file(t, str(tmp))
        result = validate(otio.adapters.read_from_file(str(tmp)), pool)
        tmp.replace(output)
        return result
    finally:
        tmp.unlink(missing_ok=True)


def compare_presenter(expected, live):
    """Ordered V5 snapshots in the same record and source timebases."""
    for key in ("fps", "origin", "events"):
        if key not in expected or key not in live:
            raise ValueError("Missing " + key)
    from speech_edit_engine.timing import parse_rate
    keys = ("source_path", "src_rate", "src_in", "src_out", "rec_in", "rec_out")
    def signature(doc):
        return [tuple(parse_rate(e[k]) if k == "src_rate" else e[k] for k in keys)
                + (Fraction(str(e.get("playback_speed", 1))),) for e in doc["events"]]
    a, b = signature(expected), signature(live)
    if not a or not b:
        raise ValueError("Empty presenter")
    if (parse_rate(expected["fps"]), expected["origin"]) != (parse_rate(live["fps"]), live["origin"]):
        return "reconform"
    if a == b:
        return "matched"
    if b[:len(a)] == a and b[len(a)][4] >= a[-1][5]:
        return "appended_tail"
    if (len(a) == len(b) and a[:-1] == b[:-1] and a[-1][:3] == b[-1][:3]
            and a[-1][6] == b[-1][6] == 1 and a[-1][4] == b[-1][4] and b[-1][3] > a[-1][3] and b[-1][5] > a[-1][5]
            and abs((b[-1][3]-a[-1][3]) * float(parse_rate(live['fps']))
                    / float(Fraction(str(b[-1][1]))) - (b[-1][5]-a[-1][5])) <= 1):
        return "extended_tail"
    return "reconform"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--pool", type=Path, help="JSON array of exact Resolve File Path strings")
    p.add_argument("--live", type=Path, help="Compare presenter snapshot JSON against input snapshot")
    args = p.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))
    if args.live:
        status = compare_presenter(load(args.input), load(args.live))
        print(status)
        raise SystemExit(0 if status == "matched" else 2)
    pool = load(args.pool) if args.pool else None
    t = otio.adapters.read_from_file(str(args.input))
    if args.output and args.output.resolve() == args.input.resolve():
        p.error("Choose a separate output")
    print(json.dumps(write_resolve(t, args.output, pool) if args.output else validate(t, pool), indent=2))
