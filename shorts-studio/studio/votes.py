"""Count A/B votes in comments. One vote per comment; ambiguous comments ("A oder B?") count for nothing."""
import re

# shortcut: one vote per comment, not per person (publishers return text only); upgrade: return author ids
EMOJI = {"\U0001F170": "A", "\U0001F171": "B"}  # 🅰 🅱
KEYWORD = re.compile(r"\b(?:option|team|antwort|variante|wahl|weg|tür|plan)\s*([ab])\b", re.I)
STANDALONE = re.compile(r"(?<![\w'’])([AB])(?![\w'’])")   # capital A/B as its own word
WHOLE = re.compile(r"^\W*([ab])\W*$", re.I)                # the whole comment is "a", "B!!", "(a)" ...
LEADING = re.compile(r"^\s*([ab])\s*[).:!,-]", re.I)       # "a) weil ...", "b: ..."


def parse(comment: str, options: dict) -> str | None:
    text = comment.strip()
    found = {v for k, v in EMOJI.items() if k in text}
    for rx in (KEYWORD, STANDALONE, WHOLE, LEADING):
        found |= {m.upper() for m in rx.findall(text)}
    low = text.lower()
    for key, opt in options.items():
        if opt["label"].lower() in low:
            found.add(key)
    return found.pop() if len(found) == 1 else None


def count(comments, options) -> dict:
    counts = {"A": 0, "B": 0}
    for c in comments:
        vote = parse(c, options)
        if vote:
            counts[vote] += 1
    return counts


def winner(counts: dict, default="A") -> str:
    if counts.get("A", 0) == counts.get("B", 0):
        return default
    return "A" if counts.get("A", 0) > counts.get("B", 0) else "B"
