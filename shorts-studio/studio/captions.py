"""Per-platform title / caption / hashtags for an episode (limits: docs/research.md)."""
from . import story as story_mod

YT_TITLE_MAX = 100
IG_HASHTAGS_MAX = 5          # Instagram limit since Dec 2025
TEXT_MAX = 2200              # Instagram caption and TikTok title limit
CTA = "Kommentiere A oder B!"
AI_NOTE = "🤖 Animiert mit KI-Unterstützung."
PLATFORM_TAG = {"youtube": "#Shorts", "instagram": "#Reels", "tiktok": "#fyp"}


def build(story, episode_id, platform, next_release=None) -> dict:
    ep = story["episodes"][episode_id]
    part = story_mod.levels(story)[episode_id] + 1
    total = story_mod.depth(story)
    tags = list(dict.fromkeys(story.get("hashtags", []) + [PLATFORM_TAG[platform]]))
    if platform == "instagram" and len(tags) > IG_HASHTAGS_MAX:
        tags = tags[:IG_HASHTAGS_MAX - 1] + [PLATFORM_TAG["instagram"]]

    lines = [ep["hook"], "", f"{story['title']} – Teil {part}/{total}: {ep['title']}"]
    if ep.get("ending"):
        lines += ["", "Das ist das Ende, für das ihr gestimmt habt. Welches Ende hättet ihr gewählt?",
                  "👉 Folgt uns für die nächste Geschichte!"]
    else:
        a, b = ep["options"]["A"]["label"], ep["options"]["B"]["label"]
        lines += ["", f"❓ {ep['question']}", f"🅰️ {a}", f"🅱️ {b}",
                  f"👉 {CTA} Die Mehrheit entscheidet, wie es weitergeht."]
        if next_release:
            lines.append(f"⏰ Teil {part + 1}: {next_release}")
    lines += ["", AI_NOTE, " ".join(tags)]
    text = "\n".join(lines)

    if platform == "youtube":
        text = text.replace("<", "").replace(">", "")  # YouTube rejects angle brackets in descriptions
        suffix = " #Shorts"
        title = f"{story['title']} – Teil {part}: {ep['title']}"
        if len(title) + len(suffix) > YT_TITLE_MAX:
            title = title[:YT_TITLE_MAX - len(suffix) - 1].rstrip() + "…"
        title += suffix
    else:
        title = ep["title"]
    return {"title": title, "text": text[:TEXT_MAX], "hashtags": tags}
