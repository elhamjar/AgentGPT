"""Render the 3D plates of one episode. Started by studio/plates.py:

    blender -b --factory-startup -P job.py -- job.json out_dir
    (or: python-with-bpy job.py job.json out_dir)
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import characters as C  # noqa: E402
import kit  # noqa: E402
import sets as S  # noqa: E402

NIGHT_LANTERN = {"strand_nacht", "hoehle", "tunnel", "meer_nacht"}   # June carries her lantern here
SPOTS = {1: [(0.0, 0.0)], 2: [(-0.42, 0.0), (0.45, 0.2)], 3: [(-0.72, 0.05), (0.05, 0.3), (0.78, 0.1)]}
BROWS = {"tense": 0.014, "mysterious": 0.008, "funny": 0.01, "happy": 0.004, "sad": -0.006}


def gpu_device():
    """Use the graphics card if Cycles finds one (AMD: HIP), else the CPU."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        return "CPU"
    for kind in ("HIP", "OPTIX", "CUDA", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices:
                d.use = d.type == kind
            return "GPU"
    return "CPU"


def build(bg, cast, chars):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.reset()
    set_h = S.SETS[bg]()
    stage = set_h.get("stage")
    spots = SPOTS.get(len(cast)) or [(-1.0 + 2.0 * i / max(1, len(cast) - 1), 0.1 * i) for i in range(len(cast))]
    who = {}
    for cid, (x, y) in zip(cast, spots):
        spec = chars[cid]
        kind = spec.get("kind")
        if kind == "robot":
            h = C.bolt((x, y, 0), stage)
        elif kind == "star":
            h = C.lumi((x, y - 0.1, 0.8), stage)
        elif kind == "ghost":
            h = C.fogman((x, y + 0.25, 0.05), stage)
        elif spec.get("beard"):
            h = C.casimir((x, y + 0.2, 0), stage, spec)
        else:
            h = C.june((x, y, 0), stage, spec)
            if bg in NIGHT_LANTERN:
                C.add_lantern(h, "R")
        h["kind"], h["x"], h["base"] = kind, x, tuple(h["root"].location)
        h["root"].rotation_euler.z = kit.rad(-18 if x > 0.1 else 18 if x < -0.1 else 0)  # turn towards the middle
        who[cid] = h
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.data.lens = 35
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.2
    return set_h, who, cam


def ease(a, b, f):
    f = max(0.0, min(1.0, f))
    return a + (b - a) * (f * f * (3 - 2 * f))


def animate(t, line, prev, set_h, who, cam, amp, seg_start):
    speaker = line["speaker"] if line["speaker"] in who else None
    mood = line.get("mood") or "mysterious"
    # camera: slow drift, small push towards whoever speaks
    def target(ln):
        sp = who.get(ln["speaker"]) if ln else None
        return (sp["x"] * 0.35, 0.45) if sp and ln.get("kind") == "scene" else (0.0, 0.0)
    f = (t - line["start"]) / 0.7 if line["start"] > seg_start else 1.0
    tx, push = [ease(a, b, f) for a, b in zip(target(prev), target(line))]
    cam.location = (0.05 + tx + 0.04 * math.sin(t * 0.37), -3.85 + push + 0.05 * math.sin(t * 0.23), 1.11 - push * 0.12)
    cam.rotation_euler = (kit.rad(84 + push * 2), 0, kit.rad(-tx * 4))
    cam.data.dof.focus_distance = abs(cam.location.y) + 0.1
    # the set
    if set_h.get("waves"):
        set_h["waves"].location = (0.3 * t, 0.5 * t, 0)
    if set_h.get("beam"):
        set_h["beam"].rotation_euler.z = kit.rad(200 + 40 * t)
    if set_h.get("stage"):
        set_h["stage"].rotation_euler = (kit.rad(2.5 * math.sin(t * 1.1)), kit.rad(1.5 * math.sin(t * 0.8)), 0)
    if set_h.get("gulls"):
        set_h["gulls"].location.x = -2 + 0.6 * t
    # the characters
    for i, (cid, h) in enumerate(who.items()):
        talking = cid == speaker
        a = amp if talking else 0.0
        phase = i * 1.7
        blink = (t + phase) % 3.7 < 0.13
        look_x = 0.0 if talking or not speaker else (0.3 if who[speaker]["x"] > h["x"] else -0.3)
        bx, by, bz = h["base"]
        kind = h["kind"]
        if kind == "robot":
            C.bolt_face(h, 0.0 if blink else 1.0, "happy" if mood == "happy" else "neutral", a)
            h["root"].location = (bx, by, bz + 0.03 * abs(math.sin(t * (6 if talking else 2.5) + phase)))
            C.pose(h, {"upper_arm.L": (0, 0, -20 - 45 * a * abs(math.sin(t * 3))), "upper_arm.R": (0, 0, 15 + 10 * math.sin(t))})
        elif kind == "star":
            C.set_eyes(h, 0.0 if blink else 1.0, (look_x, 0.05))
            C.talk(h, a)
            h["root"].location = (bx, by, bz + 0.05 * math.sin(t * 2.1 + phase))
            h["body"].rotation_euler = (0, kit.rad(8 * math.sin(t * 1.3)), kit.rad(10 * math.sin(t * 0.9)))
            h["sparkles"].rotation_euler.y = t * 0.8
        elif kind == "ghost":
            for e in h["eyes"]:
                e.scale = (0.03 * (1 + 0.5 * a), 0.01, 0.017 * (0.15 if blink else 1 + 0.6 * a))
            h["root"].location = (bx + 0.05 * math.sin(t * 0.7), by, bz + 0.06 * math.sin(t * 1.4))
            h["wisps"].rotation_euler.z = 0.3 * math.sin(t * 0.9)
            for k, arm in enumerate(h["arms"]):
                arm.rotation_euler = (kit.rad(10 * math.sin(t * 1.2 + k)), kit.rad((15 + 25 * a) * (1 if k else -1)), 0)
        else:  # people
            C.set_eyes(h, 0.0 if blink else 1.0, (look_x, 0.04))
            C.talk(h, a)
            for k, b in enumerate(h["brows"]):
                b.location.z = 0.085 + BROWS.get(mood, 0.0) + 0.01 * a * abs(math.sin(t * 4))
            g = a * (0.5 + 0.5 * math.sin(t * 2.6 + phase))
            C.pose(h, {
                "chest": (1.5 * math.sin(t * 1.6 + phase), 0, 0),
                "head": (4 * a * math.sin(t * 5), 0, look_x * 25),
                "upper_arm.L": (0, 0, -8 - 30 * g), "forearm.L": (0, 0, -25 * g),
                "upper_arm.R": (0, 0, 6 + 4 * math.sin(t + phase)),
            })


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    job = json.load(open(args[0], encoding="utf-8"))
    out = args[1]
    fps, lines, amp = job["fps"], job["lines"], job["amp"]
    n_total = int(math.ceil(job["duration"] * fps))
    done = rendered = 0
    t0 = time.time()
    for start, end, bg, cast, idx in job["segments"]:
        frames = [k for k in range(int(math.ceil(start * fps)), min(n_total, int(math.ceil(end * fps))))]
        todo = [k for k in frames if not os.path.exists(f"{out}/f_{k:05d}.png")]
        done += len(frames) - len(todo)
        if not todo:
            continue
        set_h, who, cam = build(bg, cast, job["characters"])
        sc = bpy.context.scene
        device = gpu_device()
        kit.painterly(sc, tuple(job["res"]), samples=job["samples"], device=device)
        for k in todo:
            t = k / fps
            li = max([i for i in idx if lines[i]["start"] <= t] or [idx[0]])
            prev = lines[li - 1] if li > 0 else None
            a = amp[min(len(amp) - 1, int(t * job["amp_fps"]))]
            animate(t, lines[li], prev, set_h, who, cam, a, start)
            sc.render.filepath = f"{out}/f_{k:05d}.png"
            bpy.ops.render.render(write_still=True)
            done += 1
            rendered += 1
            eta = (time.time() - t0) / rendered * (n_total - done)
            print(f"[3d] Bild {done}/{n_total} ({bg}, {device}) – noch ca. {eta / 60:.0f} min", flush=True)


main()
