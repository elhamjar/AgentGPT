"""Text-to-speech: Piper (if PIPER_MODEL is set) -> espeak-ng -> silent track (tests)."""
import os
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
SILENT_WORD_S = 0.38


def engine() -> str:
    model = os.environ.get("PIPER_MODEL")
    if model and Path(model).exists() and shutil.which("piper"):
        return "piper"
    if shutil.which("espeak-ng"):
        return "espeak"
    return "silent"


def synth(text: str, voice: dict, wav_path, engine_name=None) -> list:
    """Write speech for `text` to wav_path; return [(word, start_s, end_s), ...]."""
    engine_name = engine_name or engine()
    wav_path = Path(wav_path)
    words = text.split()
    if engine_name == "piper":
        model = voice.get("piper_model") or os.environ["PIPER_MODEL"]
        _run(["piper", "-m", model, "-f", str(wav_path)], text)
    elif engine_name == "espeak":
        _run(["espeak-ng", "-b", "1", "-v", voice.get("espeak", "de"), "-p", str(voice.get("pitch", 50)),
              "-s", str(voice.get("speed", 160)), "-w", str(wav_path), "--stdin"], text)
    else:
        write_wav(wav_path, np.zeros(int(len(words) * SILENT_WORD_S * SR), np.float32))
    return _timings(words, load_wav(wav_path))


def _run(cmd, text):
    r = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"TTS fehlgeschlagen ({cmd[0]}): {r.stderr.decode(errors='replace')[:300]}")


def _timings(words, samples):
    # shortcut: word times proportional to word length inside the audible span; upgrade: whisper alignment
    loud = np.flatnonzero(np.abs(samples) > 0.02)
    start, end = (loud[0] / SR, loud[-1] / SR) if len(loud) else (0.0, len(samples) / SR)
    weights = np.array([len(w) + 2 for w in words], float)
    edges = start + (end - start) * np.concatenate([[0], np.cumsum(weights)]) / max(weights.sum(), 1)
    return [(w, float(edges[i]), float(edges[i + 1])) for i, w in enumerate(words)]


def load_wav(path) -> np.ndarray:
    """16-bit PCM wav -> float32 mono at SR."""
    with wave.open(str(path), "rb") as f:
        rate, channels, width = f.getframerate(), f.getnchannels(), f.getsampwidth()
        raw = f.readframes(f.getnframes())
    if width != 2:
        raise ValueError(f"{path}: nur 16-bit PCM wird unterstützt")
    data = np.frombuffer(raw, "<i2").astype(np.float32) / 32768
    data = data.reshape(-1, channels).mean(axis=1)
    if rate != SR and len(data):
        # shortcut: linear resampling is fine for speech, upgrade to a polyphase filter for music
        data = np.interp(np.arange(0, len(data), rate / SR), np.arange(len(data)), data).astype(np.float32)
    return data


def write_wav(path, samples):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
