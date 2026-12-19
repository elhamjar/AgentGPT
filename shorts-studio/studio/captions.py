"""Per-platform title / caption / hashtags for an episode (limits: docs/research.md)."""
from . import story as story_mod

YT_TITLE_MAX = 100
IG_HASHTAGS_MAX = 5          # Instagram limit since Dec 2025
TEXT_MAX = 2200              # Instagram caption and TikTok title limit
CTA = "Comment A or B!"
AI_NOTE = "🤖 Animated with AI assistance."
PLATFORM_TAG = {"youtube": "#Shorts", "instagram": "#Reels", "tiktok": "#fyp"}


def build(story, episode_id, platform, next_release=None) -> dict:
    ep = story["episodes"][episode_id]
    part = story_mod.levels(story)[episode_id] + 1
    total = story_mod.depth(story)
    tags = list(dict.fromkeys(story.get("hashtags", []) + [PLATFORM_TAG[platform]]))
    if platform == "instagram" and len(tags) > IG_HASHTAGS_MAX:
        tags = tags[:IG_HASHTAGS_MAX - 1] + [PLATFORM_TAG["instagram"]]

    lines = [ep["hook"], "", f"{story['title']} – Part {part}/{total}: {ep['title']}"]
    if ep.get("ending"):
        lines += ["", "This is the ending you voted for. Which ending would you have picked?",
                  "👉 Follow for the next story!"]
    else:
        a, b = ep["options"]["A"]["label"], ep["options"]["B"]["label"]
        lines += ["", f"❓ {ep['question']}", f"🅰️ {a}", f"🅱️ {b}",
                  f"👉 {CTA} The majority decides what happens next."]
        if next_release:
            lines.append(f"⏰ Part {part + 1}: {next_release}")
    lines += ["", AI_NOTE, " ".join(tags)]
    text = "\n".join(lines)

    if platform == "youtube":
        text = text.replace("<", "").replace(">", "")  # YouTube rejects angle brackets in descriptions
        suffix = " #Shorts"
        title = f"{story['title']} – Part {part}: {ep['title']}"
        if len(title) + len(suffix) > YT_TITLE_MAX:
            title = title[:YT_TITLE_MAX - len(suffix) - 1].rstrip() + "…"
        title += suffix
    else:
        title = ep["title"]
    return {"title": title, "text": text[:TEXT_MAX], "hashtags": tags}
