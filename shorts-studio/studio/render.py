"""Render one episode: TTS -> timeline -> music mix -> Pillow frames piped into ffmpeg."""
import math
import os
import shutil
import subprocess
import tempfile
import zlib
from collections import Counter
from pathlib import Path

import numpy as np

from . import animate, music, narrator, out_dir
from . import story as story_mod
from .narrator import SR

GAP, LEAD, TAIL = 0.3, 0.15, 2.2   # seconds between lines, before the first, after the last


def build_lines(story, episode_id) -> list:
    """Spoken lines in order: hook (narrator), scenes, question or outro (narrator)."""
    ep = story["episodes"][episode_id]
    nar = story_mod.narrator_id(story)
    first, last = ep["scenes"][0], ep["scenes"][-1]
    lines = [dict(kind="hook", text=ep["hook"], speaker=nar, bg=first["bg"], cast=first.get("cast", []), mood=first.get("mood", "mysterious"))]
    for sc in ep["scenes"]:
        lines.append(dict(kind="scene", text=sc["text"], speaker=sc["speaker"], bg=sc["bg"], cast=sc.get("cast", []), mood=sc.get("mood", "mysterious")))
    if ep.get("ending"):
        end = ep["outro"]
    else:
        o = ep["options"]
        end = f"{ep['question']} A: {o['A']['label']}. Or B: {o['B']['label']}? Comment A or B!"
    lines.append(dict(kind="end", text=end, speaker=nar, bg=last["bg"], cast=last.get("cast", []), mood=last.get("mood", "mysterious")))
    return lines


def mix(voice, bgm):
    """Voice on top, music ducked while someone speaks."""
    win = int(0.25 * SR)
    c = np.concatenate([[0], np.cumsum(np.abs(voice))])
    idx = np.arange(len(voice))
    lo, hi = np.clip(idx - win, 0, len(voice)), np.clip(idx + win, 0, len(voice))
    env = (c[hi] - c[lo]) / (2 * win)
    gain = 0.30 - 0.21 * np.clip(env / 0.03, 0, 1)
    out = voice * 0.95 + bgm[:len(voice)] * gain
    peak = np.abs(out).max()
    return (out / peak * 0.97 if peak > 0.97 else out).astype(np.float32)


def frame_amplitude(voice, n_frames):
    spf = SR // animate.FPS
    rms = np.array([math.sqrt(float(np.mean(voice[i * spf:(i + 1) * spf] ** 2))) if i * spf < len(voice) else 0.0 for i in range(n_frames)])
    ref = np.percentile(rms[rms > 1e-4], 90) if np.any(rms > 1e-4) else 1.0
    return np.clip(rms / ref, 0, 1)


def render_episode(story, episode_id, out_path=None, max_seconds=None, engine=None, style=None, preview=False) -> Path:
    """style: '2d' (drawn) or '3d' (Blender); default from STUDIO_STYLE or the story's "style" field."""
    style = style or os.environ.get("STUDIO_STYLE") or story.get("style", "2d")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg nicht gefunden – bitte installieren (siehe README).")
    out_path = Path(out_path or out_dir() / story["id"] / f"{episode_id}.mp4")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ep = story["episodes"][episode_id]
    chars = story["characters"]
    lines = build_lines(story, episode_id)

    with tempfile.TemporaryDirectory() as work:
        parts, cursor = [], LEAD
        for i, line in enumerate(lines):
            wav = Path(work) / f"{i}.wav"
            words = narrator.synth(line["text"], chars[line["speaker"]].get("voice", {}), wav, engine)
            samples = narrator.load_wav(wav)
            line.update(start=cursor, end=cursor + len(samples) / SR, words=[(w, s + cursor, e + cursor) for w, s, e in words])
            parts.append((cursor, samples))
            cursor = line["end"] + GAP
        duration = cursor - GAP + TAIL
        if max_seconds:
            duration = min(duration, max_seconds)
        voice = np.zeros(int(duration * SR), np.float32)
        for at, samples in parts:
            i = int(at * SR)
            n = max(0, min(len(samples), len(voice) - i))
            voice[i:i + n] = samples[:n]

        mood = ep.get("music") or Counter(sc.get("mood", "mysterious") for sc in ep["scenes"]).most_common(1)[0][0]
        seed = zlib.crc32(f"{story['id']}/{episode_id}".encode())
        audio = mix(voice, music.pick(duration, mood, seed))
        wav_path = Path(work) / "mix.wav"
        narrator.write_wav(wav_path, audio)

        n_frames = int(math.ceil(duration * animate.FPS))
        level = story_mod.levels(story)[episode_id]
        tl = {
            "story": story, "ep": ep, "lines": lines, "duration": duration,
            "amp": frame_amplitude(voice, n_frames),
            "narrator": story_mod.narrator_id(story),
            "endcard_at": lines[-1]["start"],
            "part": "FINALE" if ep.get("ending") else f"PART {level + 1}/{story_mod.depth(story)}",
        }
        plates_dir = out_path.with_name(out_path.stem + ".plates")
        if style == "3d":
            from . import plates
            size = (animate.W // 2, animate.H // 2) if preview else (animate.W, animate.H)
            plates.render(tl, plates_dir, size, samples=12 if preview else 24)
            tl["plate"] = plates.loader(plates_dir, (animate.W, animate.H))
        part_path = out_path.with_name(out_path.name + ".part")
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{animate.W}x{animate.H}", "-r", str(animate.FPS), "-i", "-",
               "-i", str(wav_path),
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", "-f", "mp4", str(part_path)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for i in range(n_frames):
                proc.stdin.write(animate.frame(i / animate.FPS, tl).tobytes())
            proc.stdin.close()
        except BrokenPipeError:
            pass  # ffmpeg died; its error message follows below
        except BaseException:
            proc.kill()
            proc.wait()
            part_path.unlink(missing_ok=True)
            raise
        err = proc.stderr.read().decode(errors="replace")
        if proc.wait() != 0:
            part_path.unlink(missing_ok=True)
            raise RuntimeError(f"ffmpeg fehlgeschlagen: {err[-500:]}")
    os.replace(part_path, out_path)  # atomic: never leave a half-written video behind
    shutil.rmtree(plates_dir, ignore_errors=True)  # 3D frames are only kept to resume an interrupted render
    return out_path
