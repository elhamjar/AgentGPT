import json
import shutil
import subprocess

import numpy as np
import pytest

from studio import music, narrator, render


def test_music_moods():
    for mood in music.MOODS:
        m = music.make(3, mood, seed=1)
        assert len(m) == 3 * narrator.SR and 0.5 < np.abs(m).max() <= 0.91


def test_word_timings_are_ordered(tmp_path):
    words = narrator.synth("Hallo kleine Welt", {}, tmp_path / "x.wav", "silent")
    assert [w for w, _, _ in words] == ["Hallo", "kleine", "Welt"]
    assert all(a[2] <= b[1] + 1e-9 for a, b in zip(words, words[1:]))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg fehlt")
def test_render_smoke(story, tmp_path):
    out = render.render_episode(story, "e1", tmp_path / "e1.mp4", max_seconds=2, engine="silent")
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)],
                                      capture_output=True, check=True).stdout)
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (1080, 1920)
    assert any(s["codec_type"] == "audio" for s in probe["streams"])
    assert 1.8 <= float(probe["format"]["duration"]) <= 2.3
    assert not list(tmp_path.glob("*.part"))


def test_load_wav_speed_shifts_pitch(tmp_path):
    t = np.arange(narrator.SR) / narrator.SR
    narrator.write_wav(tmp_path / "a.wav", 0.5 * np.sin(2 * np.pi * 220 * t))
    fast = narrator.load_wav(tmp_path / "a.wav", speed=1.25)
    assert abs(len(fast) - narrator.SR / 1.25) < 2  # 25 % shorter -> 25 % higher
    peak_hz = np.argmax(np.abs(np.fft.rfft(fast))) * narrator.SR / len(fast)
    assert abs(peak_hz - 275) < 3


def test_elevenlabs_exact_words_and_cache(offline, monkeypatch):
    import base64
    calls = []

    class Resp:
        status_code = 200

        def json(self):
            text = "Hallo  Welt!"
            return {"audio_base64": base64.b64encode(np.zeros(narrator.ELEVEN_RATE, "<i2").tobytes()).decode(),
                    "alignment": {"characters": list(text),
                                  "character_start_times_seconds": [i * 0.1 for i in range(len(text))],
                                  "character_end_times_seconds": [i * 0.1 + 0.1 for i in range(len(text))]}}

    monkeypatch.setenv("ELEVENLABS_API_KEY", "test")
    monkeypatch.setattr(narrator.requests, "post", lambda *a, **k: calls.append(k) or Resp())
    assert narrator.engine() == "elevenlabs"
    for _ in range(2):
        words = narrator.synth("Hallo  Welt!", {"elevenlabs_voice": "v1"}, offline / "a.wav")
    assert [w for w, _, _ in words] == ["Hallo", "Welt!"]
    assert words[1][1] == pytest.approx(0.7) and words[1][2] == pytest.approx(1.2)
    assert len(narrator.load_wav(offline / "a.wav")) == narrator.SR  # 1 s at 24 kHz -> resampled
    assert len(calls) == 1  # second synth served from the cache, no credits spent


def test_chatterbox_uses_reference_and_cache(offline, monkeypatch):
    calls = []

    class Fake:
        sr = 24000

        def generate(self, text, language_id, audio_prompt_path, exaggeration):
            calls.append((language_id, audio_prompt_path, exaggeration))
            return self

        def squeeze(self, _):
            return self

        def numpy(self):
            return np.zeros(self.sr // 2, np.float32)

    ref = offline / "ref.wav"
    narrator.write_wav(ref, np.zeros(narrator.SR, np.float32))
    monkeypatch.setattr(narrator, "_chatterbox_model", lambda: Fake())
    voice = {"chatterbox_ref": str(ref), "chatterbox_exaggeration": 0.7}
    for _ in range(2):
        words = narrator.synth("Hallo Welt", voice, offline / "a.wav", "chatterbox")
    assert calls == [("en", str(ref), 0.7)]  # second line came from the cache
    assert [w for w, _, _ in words] == ["Hallo", "Welt"]
    assert len(narrator.load_wav(offline / "a.wav")) == narrator.SR // 2
