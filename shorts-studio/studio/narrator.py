"""Text-to-speech: ElevenLabs (if key) -> Chatterbox (if installed) -> Piper (voices/) -> espeak-ng -> silent (tests)."""
import base64
import functools
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
import requests

from . import ROOT, out_dir

SR = 44100
SILENT_WORD_S = 0.38
DEFAULT_PIPER = ROOT / "voices" / "en_US-john-medium.onnx"  # fetched by `python -m studio voices`
ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{}/with-timestamps"
ELEVEN_RATE = 24000  # pcm_24000 works on every ElevenLabs plan; 44.1 kHz PCM needs a higher tier
ELEVEN_DEFAULT_VOICE = "JBFqnCBsd6RMkjVDRZzb"  # premade voice "George"
# ~10 s of varied English speech: Piper reads it once per character, Chatterbox clones that timbre
REFERENCE_TEXT = ("Hello! I am so glad you are here. Tonight I will tell you a story about the sea, the wind, "
                  "and an old lighthouse that suddenly starts to shine again. Are you ready?")


def engine() -> str:
    if os.environ.get("ELEVENLABS_API_KEY"):
        return "elevenlabs"
    if importlib.util.find_spec("chatterbox"):
        return "chatterbox"
    model = ROOT / (os.environ.get("PIPER_MODEL") or DEFAULT_PIPER)
    if model.exists() and shutil.which("piper"):
        return "piper"
    if shutil.which("espeak-ng"):
        return "espeak"
    return "silent"


def synth(text: str, voice: dict, wav_path, engine_name=None) -> list:
    """Write speech for `text` to wav_path; return [(word, start_s, end_s), ...]."""
    engine_name = engine_name or engine()
    wav_path = Path(wav_path)
    words = text.split()
    if engine_name == "elevenlabs":
        return _elevenlabs(text, voice, wav_path)
    if engine_name == "chatterbox":
        _chatterbox(text, voice, wav_path)
        return _timings(words, load_wav(wav_path))
    if engine_name == "piper":
        model = ROOT / (voice.get("piper_model") or "-")
        if not model.is_file():
            model = ROOT / (os.environ.get("PIPER_MODEL") or DEFAULT_PIPER)
        pitch = float(voice.get("piper_pitch", 1.0))
        # stretch by `pitch`, then play back `pitch` times faster: tempo stays, pitch moves (cartoon voices)
        _run(["piper", "-m", str(model), "-f", str(wav_path), "--length-scale", str(voice.get("piper_length", 1.0) * pitch)], text)
        if pitch != 1.0:
            write_wav(wav_path, load_wav(wav_path, speed=pitch))
    elif engine_name == "espeak":
        _run(["espeak-ng", "-b", "1", "-v", voice.get("espeak", "de"), "-p", str(voice.get("pitch", 50)),
              "-s", str(voice.get("speed", 160)), "-w", str(wav_path), "--stdin"], text)
    else:
        write_wav(wav_path, np.zeros(int(len(words) * SILENT_WORD_S * SR), np.float32))
    return _timings(words, load_wav(wav_path))


def _elevenlabs(text, voice, wav_path):
    voice_id = voice.get("elevenlabs_voice") or ELEVEN_DEFAULT_VOICE
    model = os.environ.get("ELEVENLABS_MODEL") or "eleven_v3"
    # cache: re-rendering after a visual tweak must not spend credits again
    cache = out_dir() / "tts-cache" / (hashlib.sha1(f"{model}|{voice_id}|{text}".encode()).hexdigest() + ".json")
    if cache.exists():
        data = json.loads(cache.read_text())
    else:
        r = requests.post(ELEVEN_URL.format(voice_id), params={"output_format": f"pcm_{ELEVEN_RATE}"},
                          headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                          json={"text": text, "model_id": model}, timeout=180)
        if r.status_code != 200:
            raise RuntimeError(f"ElevenLabs {r.status_code} (Stimme {voice_id}): {r.text[:300]}")
        data = r.json()
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({k: data[k] for k in ("audio_base64", "alignment")}))
    with wave.open(str(wav_path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(ELEVEN_RATE)
        f.writeframes(base64.b64decode(data["audio_base64"]))
    return _aligned_words(data["alignment"])


@functools.lru_cache(maxsize=1)
def _chatterbox_model():
    os.environ.setdefault("MIOPEN_LOG_LEVEL", "1")  # AMD/ROCm: hide harmless "Unable to load gfx908_metadata" noise
    try:
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    except ImportError as e:  # chatterbox is installed with --no-deps, so a missing helper package shows up here
        raise RuntimeError(f"Chatterbox ist unvollständig installiert: Paket '{e.name}' fehlt. "
                           "Siehe README, Abschnitt Chatterbox, Schritt 4.") from e
    if torch.version.hip:  # AMD: MIOpen kernels crash with miopenStatusUnknownError on RDNA3; plain PyTorch ops work
        torch.backends.cudnn.enabled = False
    # ROCm builds (AMD Radeon) report their GPU through torch.cuda as well
    return ChatterboxMultilingualTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")


def _chatterbox(text, voice, wav_path):
    ref = ROOT / voice["chatterbox_ref"] if voice.get("chatterbox_ref") else _piper_reference(voice)
    exaggeration = float(voice.get("chatterbox_exaggeration", 0.5))
    key = hashlib.sha1((ref.read_bytes() if ref else b"") + f"|{exaggeration}|{text}".encode()).hexdigest()
    cache = out_dir() / "tts-cache" / f"cb-{key}.wav"  # sampling is random: cache keeps re-renders identical and fast
    if not cache.exists():
        model = _chatterbox_model()
        # shortcut: English only, like the on-screen texts in animate.py/captions.py; pass story["language"] for more
        wav = model.generate(text, language_id="en", audio_prompt_path=str(ref) if ref else None, exaggeration=exaggeration)
        cache.parent.mkdir(parents=True, exist_ok=True)
        write_wav(cache, wav.squeeze(0).numpy(), rate=model.sr)
    shutil.copyfile(cache, wav_path)


def _piper_reference(voice):
    """Character's Piper voice reading REFERENCE_TEXT (CC0 voices), or None -> Chatterbox's built-in voice."""
    if not shutil.which("piper") or not DEFAULT_PIPER.exists():
        return None
    settings = {k: voice[k] for k in ("piper_model", "piper_pitch", "piper_length") if k in voice}
    ref = ROOT / "voices" / "refs" / (hashlib.sha1(json.dumps(settings, sort_keys=True).encode()).hexdigest()[:12] + ".wav")
    if not ref.exists():
        ref.parent.mkdir(parents=True, exist_ok=True)
        synth(REFERENCE_TEXT, settings, ref, "piper")
    return ref


def _aligned_words(al):
    """ElevenLabs character timestamps -> [(word, start_s, end_s)] (exact, unlike _timings)."""
    words, cur, start, end = [], "", 0.0, 0.0
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append((cur, start, end))
            cur = ""
            continue
        start = s if not cur else start
        cur, end = cur + ch, e
    if cur:
        words.append((cur, start, end))
    return words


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


def load_wav(path, speed=1.0) -> np.ndarray:
    """16-bit PCM wav -> float32 mono at SR (speed > 1 plays faster and higher)."""
    with wave.open(str(path), "rb") as f:
        rate, channels, width = f.getframerate() * speed, f.getnchannels(), f.getsampwidth()
        raw = f.readframes(f.getnframes())
    if width != 2:
        raise ValueError(f"{path}: nur 16-bit PCM wird unterstützt")
    data = np.frombuffer(raw, "<i2").astype(np.float32) / 32768
    data = data.reshape(-1, channels).mean(axis=1)
    if rate != SR and len(data):
        # shortcut: linear resampling is fine for speech, upgrade to a polyphase filter for music
        data = np.interp(np.arange(0, len(data), rate / SR), np.arange(len(data)), data).astype(np.float32)
    return data


def write_wav(path, samples, rate=SR):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
