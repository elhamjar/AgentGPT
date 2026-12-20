"""Virality score: reach speed relative to the channel's own median, weighted by engagement.

score = (views per hour / median views per hour on that platform) * (0.5 + engagement / (2 * 4 %))
A typical post scores ~1.0. Labels: < 0.5 schwach, < 1.5 normal, < 3 gut, >= 3 viral.
"""
from datetime import datetime
from statistics import median

BENCH_ENGAGEMENT = 0.04   # 4 % (likes + comments + shares) / views is a solid short-video rate


def score(stats: dict, hours: float, median_vph: float) -> dict:
    views = stats.get("views", 0) or 0
    vph = views / max(hours, 1.0)
    engagement = (stats.get("likes", 0) + stats.get("comments", 0) + stats.get("shares", 0)) / views if views else 0.0
    value = (vph / median_vph if median_vph > 0 else 1.0) * (0.5 + engagement / (2 * BENCH_ENGAGEMENT))
    label = "viral" if value >= 3 else "gut" if value >= 1.5 else "normal" if value >= 0.5 else "schwach"
    return {"vph": round(vph, 1), "engagement": round(engagement, 4), "score": round(value, 2), "label": label}


def table(con, now=None) -> list:
    """Latest stats per posted video with virality score."""
    now = now or datetime.now()
    rows = [dict(r) for r in con.execute("""
        SELECT p.id, p.series_id, p.episode_id, p.platform, p.remote_id, p.posted_at,
               s.views, s.likes, s.comments, s.shares, s.fetched_at
        FROM posts p JOIN stats s ON s.post_id = p.id
        WHERE p.status = 'posted' AND s.rowid = (SELECT MAX(rowid) FROM stats WHERE post_id = p.id)
        ORDER BY p.posted_at""")]
    for r in rows:
        r["hours"] = max((now - datetime.fromisoformat(r["posted_at"])).total_seconds() / 3600, 0.0)
    for platform in {r["platform"] for r in rows}:
        same = [r for r in rows if r["platform"] == platform]
        med = median(r["views"] / max(r["hours"], 1.0) for r in same)
        for r in same:
            r.update(score(r, r["hours"], med))
    return rows
