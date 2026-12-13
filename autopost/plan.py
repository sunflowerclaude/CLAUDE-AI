"""Decide what to keep (jump cuts) and where the effects go."""
import re

import numpy as np

FILLERS = {"um", "uh", "uhm", "umm", "erm", "er", "hmm", "mm", "ah"}


def norm(word):
    return re.sub(r"[^a-z']", "", word.lower())


def loudness_db(audio, sr, hop_s=0.02):
    mono = audio.mean(axis=1) if audio.ndim == 2 else audio
    hop = int(sr * hop_s)
    n = len(mono) // hop
    if n == 0:
        return np.array([-120.0]), hop_s
    frames = mono[: n * hop].reshape(n, hop)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(rms), hop_s


def keep_segments(words, audio, sr, duration, cfg):
    """Union of spoken words and loud non-speech (laughs, screams), with pauses removed."""
    spans = []
    for w in words:
        if cfg.get("drop_fillers", True) and norm(w["word"]) in FILLERS:
            continue
        spans.append((w["start"], w["end"]))

    # Loud non-speech moments (reactions) so laughs/screams aren't cut out.
    db, hop = loudness_db(audio, sr)
    peak = np.percentile(db, 99) if len(db) else -120
    active = db > max(peak - 22, -45)
    i = 0
    while i < len(active):
        if active[i]:
            j = i
            while j < len(active) and active[j]:
                j += 1
            if (j - i) * hop >= 0.15:
                spans.append((i * hop, j * hop))
            i = j
        else:
            i += 1

    if not spans:
        return [(0.0, duration)]
    spans.sort()
    merged = [list(spans[0])]
    for s, e in spans[1:]:
        if s - merged[-1][1] <= cfg["max_gap"]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    segs = []
    for s, e in merged:
        s, e = max(0.0, s - cfg["pad_in"]), min(duration, e + cfg["pad_out"])
        if segs and s <= segs[-1][1]:
            segs[-1] = (segs[-1][0], e)
        elif e - s >= 0.2:
            segs.append((s, e))
    return segs or [(0.0, duration)]


def quantize(segs, fps):
    """Snap to frame indices so audio and video cut on exactly the same frames."""
    out = []
    for s, e in segs:
        a, b = int(np.ceil(s * fps)), int(np.ceil(e * fps))
        if b > a:
            out.append((a, b))
    return out


def effects(frame_segs, audio, sr, fps, cfg):
    """Return per-segment info + event lists in OUTPUT time."""
    segs, t = [], 0.0
    for k, (a, b) in enumerate(frame_segs):
        dur = (b - a) / fps
        segs.append({"k": k, "src_a": a, "src_b": b, "out_start": t, "out_end": t + dur,
                     "zoom": 1.0 if k % 2 == 0 else cfg["punch_zoom"],
                     "creep": dur > 3.0})
        t += dur
    total = t

    # Big moments: loudest points of the edited timeline.
    db, hop = loudness_db(audio, sr)
    win = max(1, int(0.3 / hop))
    db = np.convolve(db, np.ones(win) / win, mode="same")  # loud *phrases*, not single spikes
    n_big = max(1, int(total / 15 * cfg["big_moments_per_15s"])) if total > 4 else 0
    big = []
    order = np.argsort(db)[::-1]
    for idx in order:
        # Snap back to where the loud moment starts, so the zoom hits on the reaction.
        j = idx
        while j > 0 and db[j - 1] > db[idx] - 9 and (idx - j) * hop < 2.0:
            j -= 1
        tt = j * hop
        if tt < 1.5 or tt > total - 0.8:
            continue
        if all(abs(tt - x) > 4.0 for x in big):
            big.append(tt)
        if len(big) >= n_big:
            break

    # Whips: spread evenly across the cuts, avoiding big moments.
    cuts = [s["out_start"] for s in segs[1:]]
    whips = []
    if cuts and cfg["whips"] > 0:
        for i in range(cfg["whips"]):
            target = total * (i + 1) / (cfg["whips"] + 1)
            c = min(cuts, key=lambda x: abs(x - target))
            if c not in whips and all(abs(c - b) > 1.0 for b in big):
                whips.append(c)
    return segs, sorted(big), sorted(whips), total


def snap_to_sentence(t, words, window=2.0):
    """Move a big moment back to the first word of the sentence it lands in (reactions start sentences)."""
    starts = [w["start"] for i, w in enumerate(words)
              if t - window <= w["start"] <= t + 0.05 and (i == 0 or words[i - 1]["word"][-1:] in ".?!")]
    return max(starts) if starts else t
