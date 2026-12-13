"""Edit a raw talking/reaction clip into a 1080x1920 high-energy Short.

    python -m autopost.edit inbox/my_clip.mp4            -> out/my_clip/
"""
import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.io import wavfile

from . import FONTS, ROOT, captions, groq, load_config, metadata, plan, sfx

W, H, SR = 1080, 1920, 48000


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                         check=True, capture_output=True, text=True).stdout
    info = json.loads(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []):
        rot = int(sd.get("rotation", 0) or 0)
    if abs(rot) in (90, 270):
        w, h = h, w
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    return w, h, float(info["format"]["duration"]), has_audio


def layout(w, h, fps):
    """ffmpeg filter producing 1080x1920 frames; returns (filter, anchor_y, face_y, caption_y)."""
    if w / h <= 0.75:  # portrait-ish: fill the screen
        f = f"[0:v]fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[v]"
        return f, H * 0.45, H * 0.36, 1340
    fg_h = int(round(W * h / w / 2) * 2)
    y = max(0, min(400, H - fg_h - 620))
    f = (f"[0:v]fps={fps},split[a][b];"
         f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:2,eq=brightness=-0.12[bg];"
         f"[b]scale={W}:{fg_h}[fg];[bg][fg]overlay=0:{y},setsar=1[v]")
    return f, y + fg_h / 2, y + fg_h * 0.4, int(max(1250, min(1500, y + fg_h + 160)))


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


class Motion:
    def __init__(self, segs, big, whips, anchor_y, face_y, ecfg):
        self.segs, self.big, self.whips = segs, big, whips
        self.anchor_y, self.face_y = anchor_y, face_y
        self.whip_out = {round(s["out_end"], 4) for s in segs if any(abs(s["out_end"] - w) < 1e-6 for w in whips)}

    def __call__(self, t, seg):
        u = (t - seg["out_start"]) / max(seg["out_end"] - seg["out_start"], 1e-6)
        z = seg["zoom"] * (1 + 0.07 * u if seg["creep"] else 1)
        ay, dx, dy, blur = self.anchor_y, 0.0, 0.0, 0.0
        dt = t - seg["out_start"]
        is_whip_in = any(abs(seg["out_start"] - w) < 1e-6 for w in self.whips)
        if seg["k"] > 0 and dt < 0.15:
            d = (1 - dt / 0.15) ** 2
            if is_whip_in:
                z *= 1 + 0.16 * d
                blur = 45 * d
            else:
                z *= 1 + 0.04 * d
        if round(seg["out_end"], 4) in self.whip_out and seg["out_end"] - t < 0.1:
            blur = max(blur, 45 * (1 - (seg["out_end"] - t) / 0.1))
        for b in self.big:
            db = t - b
            if -0.08 < db < 1.0:
                env = smooth((db + 0.08) / 0.08) if db < 0 else (1.0 if db < 0.75 else 1 - smooth((db - 0.75) / 0.25))
                z = max(z, 1.0 + 0.28 * env)
                ay = self.anchor_y + (self.face_y - self.anchor_y) * env
                if 0 <= db < 0.45:
                    amp = 14 * (1 - db / 0.45)
                    dx, dy = amp * math.sin(2 * math.pi * 23 * db), amp * math.cos(2 * math.pi * 19 * db)
                    z = max(z, 1.04)
        return z, ay, dx, dy, blur


def transform(frame, z, ay, dx, dy, blur):
    if abs(z - 1) > 1e-3 or dx or dy:
        m = np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * ay + dy]])
        frame = cv2.warpAffine(frame, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
    if blur >= 3:
        k = int(blur) | 1
        frame = cv2.blur(frame, (1, k))
    return frame


def edit(src, out_root=None, cfg=None):
    cfg = cfg or load_config()
    ecfg = cfg["edit"]
    src = Path(src).resolve()
    stem = re.sub(r"[^\w\- ]+", "", src.stem).strip() or "clip"
    out_dir = Path(out_root or ROOT / "out") / stem
    work = out_dir / "work"
    work.mkdir(parents=True, exist_ok=True)
    fps = ecfg["fps"]

    w, h, duration, has_audio = probe(src)
    print(f"[edit] {src.name}: {w}x{h}, {duration:.1f}s")

    # 1. Audio: full-quality track for the edit + small mono file for transcription.
    wav = work / "audio.wav"
    if has_audio:
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "2", "-ar", str(SR), "-c:a", "pcm_f32le", str(wav)])
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(work / "speech.mp3")])
        _, audio = wavfile.read(wav)
        audio = audio.astype(np.float32)
    else:
        audio = np.zeros((int(duration * SR), 2), np.float32)

    # 2. Transcribe (word timestamps).
    tr = groq.transcribe(work / "speech.mp3") if has_audio else {"text": "", "words": []}
    (work / "transcript.json").write_text(json.dumps(tr, indent=1))
    print(f"[edit] transcript: {tr['text'][:120]!r}")

    # 3. Cut plan.
    segs_src = plan.keep_segments(tr["words"], audio, SR, duration, ecfg)
    fsegs = plan.quantize(segs_src, fps)

    # 4. Edited audio (8 ms fades at every cut).
    fade = int(SR * 0.008)
    pieces = []
    for a, b in fsegs:
        p = audio[int(a / fps * SR): int(b / fps * SR)].copy()
        if len(p) > 2 * fade:
            ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
            p[:fade] *= ramp
            p[-fade:] *= ramp[::-1]
        pieces.append(p)
    edited = np.concatenate(pieces) if pieces else audio

    segs, big, whips, total = plan.effects(fsegs, edited, SR, fps, ecfg)
    words = captions.remap_words(tr["words"], segs, fps)
    big = [plan.snap_to_sentence(b, words) for b in big]
    print(f"[edit] {len(segs)} cuts, {duration:.1f}s -> {total:.1f}s, big moments {[round(b, 1) for b in big]}, whips {[round(x, 1) for x in whips]}")

    # 5. Packaging (hook title, captions per platform).
    # Name your file like "I tried the spiciest chip.mp4" and it's used as a title hint.
    hint = src.stem.replace("_", " ").replace("-", " ")
    meta = metadata.generate(tr["text"], hint if len(hint.split()) >= 3 and not re.search(r"\d{4}", hint) else None)
    hook = [meta["hook_line1"], meta["hook_line2"]]

    # 6. SFX: pop on hook, whoosh into whips, boom on big moments.
    if ecfg.get("sfx", True):
        edited = np.concatenate([edited, np.zeros((SR, 2), np.float32)])
        sfx.mix_into(edited, sfx.pop(), 0.03)
        for i, x in enumerate(whips):
            sfx.mix_into(edited, sfx.whoosh(seed=i), x - 0.2)
        for b in big:
            sfx.mix_into(edited, sfx.boom(), b)
        edited = edited[: int(total * SR)]
    wavfile.write(work / "edited.wav", SR, np.clip(edited, -1, 1).astype(np.float32))

    # 7. Captions.
    lay, anchor_y, face_y, cap_y = layout(w, h, fps)
    (work / "captions.ass").write_text(
        captions.build_ass(words, hook, ecfg["hook_seconds"], total, cap_y, ecfg["caption_words"]))

    # 8. Render: decode -> per-frame motion -> encode with captions + loudness normalisation.
    final = out_dir / f"{stem} - Shorts Edit.mp4"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-filter_complex", lay, "-map", "[v]",
                            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(fps), "-i", "-", "-i", "edited.wav",
                            "-vf", f"ass=captions.ass:fontsdir={FONTS}",
                            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR),
                            "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                            "-shortest", str(final)], stdin=subprocess.PIPE, cwd=work)
    motion = Motion(segs, big, whips, anchor_y, face_y, ecfg)
    fsize, i, si, out_i = W * H * 3, 0, 0, 0
    while si < len(segs):
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        seg = segs[si]
        if i >= seg["src_a"]:
            frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            t = out_i / fps
            enc.stdin.write(transform(frame, *motion(t, seg)).tobytes())
            out_i += 1
            if i + 1 >= seg["src_b"]:
                si += 1
        i += 1
    dec.stdout.close()
    dec.terminate()
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("[edit] encoder failed")

    post = metadata.for_platforms(meta, cfg["post"])
    info = {"video": final.name, "source": src.name, "duration": round(out_i / fps, 2), "meta": meta, "post": post}
    (out_dir / "post.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
    print(f"[edit] done -> {final}")
    return final, out_dir / "post.json"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("videos", nargs="+")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()
    for v in args.videos:
        edit(v, args.out)


if __name__ == "__main__":
    main()
