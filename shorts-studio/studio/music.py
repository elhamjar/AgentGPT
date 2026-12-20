"""Procedural royalty-free background music (numpy), or a random own track from music/."""
import random
import shutil
import subprocess
from pathlib import Path

import numpy as np

from . import ROOT
from .narrator import SR

MINOR, MAJOR = (0, 2, 3, 5, 7, 8, 10), (0, 2, 4, 5, 7, 9, 11)
# mood -> bpm, root (midi), scale, chord degrees per bar, drums, arpeggio
MOODS = {
    "mysterious": (84, 57, MINOR, (0, 5, 3, 4), False, True),
    "tense": (118, 50, MINOR, (0, 0, 5, 6), True, True),
    "happy": (112, 60, MAJOR, (0, 4, 5, 3), True, True),
    "sad": (70, 52, MINOR, (0, 3, 5, 4), False, False),
    "epic": (100, 50, MINOR, (0, 5, 2, 6), True, False),
}


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _note(freq, seconds, harmonics=(1.0,), attack=0.01, decay=None):
    t = np.arange(int(seconds * SR)) / SR
    wave = sum(a * np.sin(2 * np.pi * freq * (i + 1) * t) for i, a in enumerate(harmonics))
    env = np.minimum(1, t / attack) * (np.exp(-t / decay) if decay else np.minimum(1, (seconds - t) / 0.15))
    return (wave * env).astype(np.float32)


def _add(buf, sound, at):
    i = int(at * SR)
    if i < len(buf):
        n = min(len(sound), len(buf) - i)
        buf[i:i + n] += sound[:n]


def make(seconds, mood="mysterious", seed=0) -> np.ndarray:
    bpm, root, scale, prog, drums, arp = MOODS.get(mood, MOODS["mysterious"])
    rng = random.Random(seed)
    beat = 60 / bpm
    bar = 4 * beat
    buf = np.zeros(int(seconds * SR) + SR, np.float32)
    rng_np = np.random.default_rng(seed)
    noise = rng_np.uniform(-1, 1, int(0.2 * SR)).astype(np.float32)
    tk = np.arange(int(0.35 * SR)) / SR
    kick = (np.sin(2 * np.pi * (45 * tk + 90 * (1 - np.exp(-tk * 30)) / 30)) * np.exp(-tk / 0.12)).astype(np.float32)
    snare = noise * np.exp(-np.arange(len(noise)) / SR / 0.06).astype(np.float32)
    hat = np.diff(noise[:int(0.05 * SR)], prepend=0) * np.exp(-np.arange(int(0.05 * SR)) / SR / 0.015)
    degrees = list(prog)
    if rng.random() < 0.5:  # small per-episode variation
        degrees[1], degrees[2] = degrees[2], degrees[1]
    for b in range(int(seconds / bar) + 1):
        t0 = b * bar
        deg = degrees[b % len(degrees)]
        chord = [root + scale[(deg + k) % 7] + 12 * ((deg + k) // 7) for k in (0, 2, 4)]
        for m in chord:  # soft pad
            _add(buf, 0.07 * _note(_hz(m), bar, (1, 0.35, 0.15), attack=0.4), t0)
        for q in range(4):  # bass on every beat
            _add(buf, 0.22 * _note(_hz(chord[0] - 12), beat * 0.9, (1, 0.5), decay=0.35), t0 + q * beat)
        if arp:
            for e in range(8):
                m = chord[rng.choice((0, 1, 2))] + 12
                _add(buf, 0.06 * _note(_hz(m), beat * 0.6, (1, 0.2), decay=0.18), t0 + e * beat / 2)
        if drums:
            for q in range(4):
                _add(buf, 0.5 * (kick if q % 2 == 0 else snare * 0.6), t0 + q * beat)
                _add(buf, 0.08 * hat, t0 + q * beat + beat / 2)
    out = np.tanh(buf[:int(seconds * SR)] * 1.5)
    fade = min(len(out) // 2, SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[len(out) - fade:] *= np.linspace(1, 0, fade)
    return (out / max(1e-6, np.abs(out).max()) * 0.9).astype(np.float32)


def pick(seconds, mood="mysterious", seed=0, music_dir=None) -> np.ndarray:
    """Own track from music/ (looped/trimmed) if present, else procedural music."""
    files = sorted(p for p in Path(music_dir or ROOT / "music").glob("*") if p.suffix.lower() in {".wav", ".mp3", ".ogg", ".flac", ".m4a"})
    if not files or not shutil.which("ffmpeg"):
        return make(seconds, mood, seed)
    path = random.Random(seed).choice(files)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    data = np.frombuffer(raw, np.float32)
    if not len(data):
        return make(seconds, mood, seed)
    n = int(seconds * SR)
    return np.resize(data, n).astype(np.float32)  # np.resize repeats the track to fill
