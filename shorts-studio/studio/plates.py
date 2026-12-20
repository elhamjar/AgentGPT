"""3D picture plates: Blender renders the scenes, the normal pipeline draws captions and cards on top.

The Blender side lives in studio/scene3d (runs inside Blender). This module only writes the job file,
starts Blender and hands the finished frames to animate.frame().
"""
import glob
import json
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image

JOB_SCRIPT = Path(__file__).parent / "scene3d" / "job.py"
FPS = 12  # painted look "on twos"; also halves the render time


def find_blender() -> str:
    """BLENDER env var, blender on PATH, or the newest Windows install."""
    exe = os.environ.get("BLENDER") or shutil.which("blender")
    if not exe:
        found = sorted(glob.glob("C:/Program Files/Blender Foundation/Blender */blender.exe"))
        exe = found[-1] if found else None
    if not exe:
        raise RuntimeError("Blender nicht gefunden – Blender 5 installieren (siehe README, Abschnitt 3D) "
                           "oder BLENDER=<Pfad zu blender.exe> in .env setzen.")
    return exe


def segments(lines, duration):
    """Consecutive lines with the same set and cast share one built scene: [(start, end, bg, cast, [line idx])]."""
    out = []
    for i, ln in enumerate(lines):
        start = 0.0 if i == 0 else ln["start"]
        key = (ln["bg"], tuple(ln.get("cast", [])))
        if out and (out[-1][2], out[-1][3]) == key:
            out[-1][4].append(i)
        else:
            if out:
                out[-1][1] = start
            out.append([start, duration, key[0], key[1], [i]])
    return [tuple(s) for s in out]


def job_for(tl, res=(1080, 1920), samples=24):
    lines = [{k: ln.get(k) for k in ("kind", "speaker", "bg", "cast", "mood", "start", "end")} for ln in tl["lines"]]
    chars = {k: v for k, v in tl["story"]["characters"].items() if not v.get("narrator")}
    return {"fps": FPS, "duration": tl["duration"], "res": list(res), "samples": samples, "lines": lines,
            "segments": segments(lines, tl["duration"]), "amp": [round(float(a), 3) for a in tl["amp"]],
            "amp_fps": 30, "characters": chars}


def render(tl, plates_dir: Path, res=(1080, 1920), samples=24, log=print) -> Path:
    """Render every 3D frame into plates_dir (resumes: frames already there are kept if the job is unchanged)."""
    plates_dir = Path(plates_dir)
    job = job_for(tl, res, samples)
    job_path = plates_dir / "job.json"
    text = json.dumps(job, sort_keys=True)
    if job_path.exists() and job_path.read_text(encoding="utf-8") != text:
        shutil.rmtree(plates_dir)  # story or timing changed: old frames no longer match
    plates_dir.mkdir(parents=True, exist_ok=True)
    job_path.write_text(text, encoding="utf-8")
    exe = find_blender()
    if "python" in Path(exe).name.lower():  # a Python with the bpy module (used for tests in the cloud)
        cmd = [exe, str(JOB_SCRIPT), str(job_path), str(plates_dir)]
    else:
        cmd = [exe, "-b", "--factory-startup", "-P", str(JOB_SCRIPT), "--", str(job_path), str(plates_dir)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    tail = []
    for line in proc.stdout:
        tail = (tail + [line.rstrip()])[-40:]
        if line.startswith("[3d]"):
            log(line.rstrip())
    if proc.wait() != 0:
        raise RuntimeError("Blender-Rendern fehlgeschlagen:\n" + "\n".join(tail))
    return plates_dir


def loader(plates_dir: Path, size):
    """t (seconds) -> RGB plate for that moment (each 3D frame is held for 30/FPS video frames)."""
    cache = {}

    def plate(t):
        k = int(t * FPS)
        if k not in cache:
            cache.clear()
            path = Path(plates_dir) / f"f_{k:05d}.png"
            if not path.exists():  # last frame after the end of the audio
                path = sorted(Path(plates_dir).glob("f_*.png"))[-1]
            cache[k] = Image.open(path).convert("RGB").resize(size)
        return cache[k].copy()
    return plate
