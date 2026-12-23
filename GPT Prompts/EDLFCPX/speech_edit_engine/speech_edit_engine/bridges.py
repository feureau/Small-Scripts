"""Read-only presenter pacing checks on full-band mono source handles."""
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from .timing import parse_rate


def edge(event, extraction, incoming):
    """Estimate quiet inside one kept edge, in ms, at several sensitivities."""
    fps = float(parse_rate(event['src_rate']))
    cut = event['src_in' if incoming else 'src_out'] / fps
    cut -= float(extraction.get('audio_to_video_offset_sec', 0))
    with sf.SoundFile(extraction['fullband_wav']) as wav:
        if wav.channels != 1:
            raise ValueError('Supply the selected mono mic')
        rate = wav.samplerate
        step = round(rate * .02)
        pos = round(cut * rate)
        if not 0 <= pos <= len(wav):
            raise ValueError('Boundary outside mic recording')
        before = min(50, pos // step)
        after = min(50, (len(wav) - pos) // step)
        wav.seek(pos - before * step)
        samples = wav.read((before + after) * step).reshape(-1, step)
    power = abs(np.fft.rfft(samples * np.hanning(step))) ** 2 / step ** 2
    bands = np.stack([power[:, lo:hi].sum(1) for lo, hi in
                      [(2, 22), (22, 65), (65, 190)]], axis=1)
    db = 10 * np.log10(bands + 1e-12)
    # Near a recording edge there may be only a few room-tone windows.
    floor = np.percentile(db, 12, axis=0)
    if min(before, after) < 10 and not np.any(db > floor + 12):
        floor = np.percentile(db, 6, axis=0)
    margin = np.max(db - np.maximum(floor + [8, 9, 10], [-54, -65, -72]), axis=1)
    inside = margin[before:] if incoming else margin[:before][::-1]
    count = int((event['src_out'] - event['src_in']) / fps * rate / step)
    inside = inside[:count]
    quiet = []
    for threshold in (1, 4, 7):
        hits = np.flatnonzero(inside > threshold)
        quiet.append(round(int(hits[0]) * step * 1000 / rate) if hits.size else None)
    return quiet


FALLBACK_MS = {
    'continuation': (125, 210), 'clause': (210, 290),
    'sentence': (330, 420), 'topic': (420, 625),
}


def cadence_target(kind, profiles):
    """Prefer verified same-section examples, then the current speaker/session."""
    if kind == 'hold':
        return None, 'preserve', 0
    if kind not in FALLBACK_MS:
        raise ValueError(f'Unknown transition {kind}')
    for scope, profile in profiles:
        values = profile.get(kind, [])
        if len(values) >= 5 and all(np.isfinite(x) and x >= 0 for x in values):
            q1, median, q3 = np.percentile(values, [25, 50, 75])
            # Allow a frame of measurement/rounding tolerance around the median.
            limits = [round(min(q1, median - 42)), round(max(q3, median + 42))]
            limits[0] = max(0, limits[0])
            return limits, scope, len(values)
    return list(FALLBACK_MS[kind]), 'fallback', 0


def classify(tail, lead, sentence, *, kind=None, profiles=(), fps=24):
    kind = kind or ('sentence' if sentence else 'continuation')
    limits, basis, count = cadence_target(kind, profiles)
    totals = [a + b if None not in (a, b) else None for a, b in zip(tail, lead)]
    flags = []
    if None in totals or max(totals) - min(totals) > 120:
        flags.append('uncertain')
    if limits and totals[1] is not None:
        if totals[1] < limits[0]:
            flags.append('tight')
        if totals[1] > limits[1]:
            flags.append('long')
    if limits and lead[1] is not None and lead[1] > 220 and 'long' in flags:
        flags.append('excess_lead')
    if 0 in (lead[1], tail[1]):
        flags.append('check_phoneme')
    return dict(transition=kind, pacing_basis=basis, sample_count=count, target_ms=limits,
                target_frames=[round(x * fps / 1000) for x in limits] if limits else None,
                tail_ms=tail[1], lead_ms=lead[1],
                pause_estimates_ms=totals, flags=flags)


def audit_bridges(cut):
    from speech_edit_engine.timing import record_rate
    sources = {x['source_id']: x for x in cut.get('extractions', [])}
    events = cut['events']
    rows = []
    for left, right in zip(events, events[1:]):
        sentence = left.get('text', '').rstrip().rstrip('"”’').endswith(('.', '?', '!'))
        text = left.get('text', '').rstrip().rstrip('"”’')
        guess = 'sentence' if sentence else ('clause' if text.endswith((',', ';', ':')) else 'continuation')
        kind = right.get('transition_in', guess)
        profiles = [('section', right.get('cadence_ms', {})), ('session', cut.get('cadence_ms', {}))]
        row = dict(outgoing=left['event_id'], incoming=right['event_id'],
                   record_frame=right.get('rec_in'), sentence_candidate=sentence)
        try:
            row.update(classify(edge(left, sources[left['source_id']], False),
                                edge(right, sources[right['source_id']], True), sentence,
                                kind=kind, profiles=profiles, fps=record_rate(cut)))
        except (KeyError, OSError, RuntimeError, ValueError, TypeError, ZeroDivisionError) as exc:
            row.update(flags=['unmeasured'], reason=str(exc))
        rows.append(row)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cutlist', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit_bridges(json.loads(args.cutlist.read_bytes())), indent=2))
