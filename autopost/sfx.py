"""Synthesized, copyright-free sound effects (48 kHz stereo float32)."""
import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000


def _stereo(x, pan=None):
    if pan is None:
        return np.stack([x, x], axis=1)
    return np.stack([x * np.sqrt(1 - pan), x * np.sqrt(pan)], axis=1)


def whoosh(dur=0.38, gain=0.5, seed=0):
    n = int(SR * dur)
    noise = np.random.default_rng(seed).standard_normal(n)
    out = np.zeros(n)
    hop = 512
    for i in range(0, n, hop):
        u = i / n
        fc = 300 + 3500 * np.sin(np.pi * u)  # 300 -> 3800 -> 300 Hz
        sos = butter(2, [max(fc * 0.6, 40), min(fc * 1.4, SR / 2 - 100)], btype="band", fs=SR, output="sos")
        out[i:i + hop] = sosfilt(sos, noise[i:i + hop])
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
    out = out * env
    out = out / (np.abs(out).max() + 1e-9) * gain
    return _stereo(out, pan=np.linspace(0.25, 0.75, n))


def boom(gain=0.7):
    dur = 0.9
    t = np.arange(int(SR * dur)) / SR
    freq = 38 + 32 * np.exp(-t * 6)  # 70 -> 38 Hz
    body = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-3.2 * t)
    click = np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 60)
    click = sosfilt(butter(2, 900, fs=SR, output="sos"), click)
    x = np.tanh(1.8 * (body + 0.4 * click))
    return _stereo(x / np.abs(x).max() * gain)


def pop(gain=0.35):
    t = np.arange(int(SR * 0.09)) / SR
    freq = 500 + 900 * t / t[-1]
    x = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 45)
    return _stereo(x * gain)


def mix_into(track, clip, at_seconds):
    i = int(at_seconds * SR)
    if i < 0:
        clip, i = clip[-i:], 0
    end = min(len(track), i + len(clip))
    if end > i:
        track[i:end] += clip[:end - i]
