"""CLI: python -m studio <render|schedule|run|dashboard|voices|auth|story-new> ..."""
import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from . import ROOT, db, scheduler
from . import story as story_mod


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m studio", description="Shorts Studio – verzweigte Cartoon-Shorts")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="Episoden rendern (Standard: alle)")
    r.add_argument("story")
    r.add_argument("--episode", help="nur diese Episode, z. B. e1")
    r.add_argument("--seconds", type=float, help="nur die ersten N Sekunden (Test)")
    r.add_argument("--style", choices=["2d", "3d"], help="Zeichenstil (Standard: aus der Geschichte)")
    r.add_argument("--preview", action="store_true", help="3D in halber Auflösung, schneller (zum Ansehen)")
    s = sub.add_parser("schedule", help="neue Serie mit Release-Zeiten anlegen")
    s.add_argument("story")
    s.add_argument("--start", required=True, help='erste Folge, z. B. "2026-12-20 18:00"')
    s.add_argument("--every-hours", type=float, default=24)
    s.add_argument("--platforms", default="youtube,instagram,tiktok")
    u = sub.add_parser("run", help="Scheduler starten (postet zu den Release-Zeiten)")
    u.add_argument("--once", action="store_true", help="nur ein Durchlauf")
    sub.add_parser("dashboard", help="Dashboard im Browser öffnen")
    sub.add_parser("voices", help="englische Piper-Stimmen (Public Domain) nach voices/ laden")
    a = sub.add_parser("auth", help="einmalige Anmeldung bei einer Plattform")
    a.add_argument("platform", choices=["youtube", "tiktok"])
    g = sub.add_parser("story-new", help="neue Geschichte per LLM erzeugen (optional)")
    g.add_argument("premise")
    g.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    if args.cmd == "render":
        from .render import render_episode
        story = story_mod.load(args.story)
        for eid in [args.episode] if args.episode else list(story["episodes"]):
            print(f"Rendere {eid} ...", flush=True)
            print(" ->", render_episode(story, eid, max_seconds=args.seconds, style=args.style, preview=args.preview))
    elif args.cmd == "schedule":
        start = datetime.fromisoformat(args.start.replace(" ", "T"))
        sid = scheduler.create_series(db.connect(), args.story, start, args.every_hours, args.platforms.split(","))
        print(f"Serie {sid} angelegt, erste Folge {start:%d.%m.%Y %H:%M}.")
    elif args.cmd == "run":
        con = db.connect()
        if args.once:
            print("\n".join(scheduler.run_once(con)) or "Nichts fällig.")
        else:
            scheduler.loop(con)
    elif args.cmd == "dashboard":
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(Path(__file__).with_name("app.py"))], cwd=ROOT)
    elif args.cmd == "voices":
        import urllib.request
        for name in ("en_US-john-medium", "en_US-norman-medium", "en_US-ljspeech-high"):  # all public domain
            lang, speaker, quality = name.split("-")
            for ext in (".onnx", ".onnx.json"):
                dest = ROOT / "voices" / (name + ext)
                if not dest.exists():
                    dest.parent.mkdir(exist_ok=True)
                    print("Lade", dest.name, "...", flush=True)
                    url = f"https://huggingface.co/rhasspy/piper-voices/resolve/main/{lang[:2]}/{lang}/{speaker}/{quality}/{name}{ext}"
                    part = dest.parent / (dest.name + ".part")  # no half-downloaded model if interrupted
                    urllib.request.urlretrieve(url, part)
                    part.rename(dest)
        print("Stimmen bereit in voices/.")
    elif args.cmd == "auth":
        from .publish import tiktok, youtube
        (youtube if args.platform == "youtube" else tiktok).auth()
        print("Angemeldet, Token gespeichert in tokens/.")
    elif args.cmd == "story-new":
        out = args.out or ROOT / "stories" / f"neu-{datetime.now():%Y%m%d-%H%M}.json"
        print("Gespeichert:", story_mod.generate(args.premise, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
