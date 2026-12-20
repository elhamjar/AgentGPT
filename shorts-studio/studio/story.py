"""Load and validate branching story JSON (schema: docs/architecture.md)."""
import json
import os
from pathlib import Path

KINDS = {"human", "robot", "star", "ghost"}


def load(path) -> dict:
    story = json.loads(Path(path).read_text(encoding="utf-8"))
    validate(story)
    return story


def validate(story: dict) -> None:
    problems = []
    for key in ("id", "title", "start", "characters", "episodes"):
        if key not in story:
            problems.append(f"Feld '{key}' fehlt")
    if problems:
        raise ValueError("; ".join(problems))
    chars, eps = story["characters"], story["episodes"]
    narrators = [c for c, spec in chars.items() if spec.get("narrator")]
    if len(narrators) != 1:
        problems.append("genau eine Figur braucht 'narrator': true")
    for cid, spec in chars.items():
        if not spec.get("narrator") and spec.get("kind") not in KINDS:
            problems.append(f"Figur {cid}: 'kind' muss eins von {sorted(KINDS)} sein")
    if story["start"] not in eps:
        problems.append(f"start '{story['start']}' ist keine Episode")
    for eid, ep in eps.items():
        for key in ("title", "hook"):
            if not ep.get(key):
                problems.append(f"{eid}: '{key}' fehlt")
        if not ep.get("scenes"):
            problems.append(f"{eid}: keine Szenen")
        for i, sc in enumerate(ep.get("scenes", [])):
            if not sc.get("bg") or not sc.get("text"):
                problems.append(f"{eid} Szene {i}: 'bg' und 'text' sind Pflicht")
            if sc.get("speaker") not in chars:
                problems.append(f"{eid} Szene {i}: unbekannter Sprecher {sc.get('speaker')!r}")
            for c in sc.get("cast", []):
                if c not in chars:
                    problems.append(f"{eid} Szene {i}: unbekannte Figur {c!r} in cast")
        if ep.get("ending"):
            if not ep.get("outro"):
                problems.append(f"{eid}: Ende braucht 'outro'")
        else:
            opts = ep.get("options", {})
            if not ep.get("question") or set(opts) != {"A", "B"}:
                problems.append(f"{eid}: braucht 'question' und options A + B (oder 'ending': true)")
            for k, opt in opts.items():
                if not opt.get("label") or opt.get("next") not in eps:
                    problems.append(f"{eid} Option {k}: 'label' fehlt oder 'next' zeigt ins Leere")
    if not problems:
        problems += _tree_problems(story)
    if problems:
        raise ValueError("Story ungültig: " + "; ".join(problems))


def _tree_problems(story) -> list[str]:
    eps, seen, stack = story["episodes"], set(), [(story["start"], ())]
    while stack:
        eid, path = stack.pop()
        if eid in path:
            return [f"Zyklus über {eid}"]
        seen.add(eid)
        for opt in eps[eid].get("options", {}).values():
            stack.append((opt["next"], path + (eid,)))
    missing = set(eps) - seen
    return [f"nicht erreichbar: {sorted(missing)}"] if missing else []


def levels(story) -> dict:
    """Episode id -> distance from start (start = 0)."""
    eps, result, frontier = story["episodes"], {story["start"]: 0}, [story["start"]]
    while frontier:
        nxt = []
        for eid in frontier:
            for opt in eps[eid].get("options", {}).values():
                if opt["next"] not in result:
                    result[opt["next"]] = result[eid] + 1
                    nxt.append(opt["next"])
        frontier = nxt
    return result


def depth(story) -> int:
    return max(levels(story).values()) + 1


def narrator_id(story) -> str:
    return next(c for c, spec in story["characters"].items() if spec.get("narrator"))


# --- optional: generate a new story with an LLM ---------------------------------

def available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("STORY_MODEL"))


PROMPT = """You write an original, gripping, family-friendly cartoon story in natural spoken American English
for vertical short videos (TikTok/Reels/Shorts). No existing brands or characters.
Format: branching, depth 3 (1 start -> 2 episodes -> 4 endings = 7 episodes). Each episode 30-50 seconds
spoken (about 70-90 words in the scenes), a strong hook (max. 15 words), 4-5 scenes.
Non-endings end with a real A/B decision (both options tempting; labels 2-5 words, no shared words).
Reply ONLY with JSON in exactly this schema (example file follows):
"""


def generate(premise: str, out_path) -> Path:
    """Ask the LLM for a new story JSON, validate it, write it. Raises on any failure."""
    if not available():
        raise RuntimeError("ANTHROPIC_API_KEY und STORY_MODEL in .env setzen – sonst nur die fertigen Geschichten.")
    import anthropic  # optional dependency, only needed here

    example = (Path(__file__).resolve().parent.parent / "stories" / "gullrock.json").read_text(encoding="utf-8")
    client = anthropic.Anthropic()
    try:
        with client.messages.stream(
            model=os.environ["STORY_MODEL"],
            max_tokens=16000,
            system=PROMPT + example,
            messages=[{"role": "user", "content": f"Prämisse: {premise}"}],
        ) as stream:
            msg = stream.get_final_message()
    except anthropic.APIError as e:
        raise RuntimeError(f"LLM-Anfrage fehlgeschlagen: {e}") from e
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"LLM hat nicht sauber beendet (stop_reason={msg.stop_reason})")
    text = "".join(b.text for b in msg.content if b.type == "text")
    story = json.loads(text[text.find("{"): text.rfind("}") + 1])
    validate(story)
    out_path = Path(out_path)
    out_path.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path
