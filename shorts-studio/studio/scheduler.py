"""Release loop: at each level's release time decide the episode (votes), render if needed, post.

Double-post protection: a post row is committed as 'uploading' before the upload starts and is never
retried automatically ('uploading'/'failed' need a human look, see docs/architecture.md).
"""
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import ROOT, captions, out_dir, votes
from . import story as story_mod
from .publish import PLATFORMS, get
from .render import render_episode

FMT = "%Y-%m-%dT%H:%M"
STATS_EVERY_MIN = 30


def now_str(now=None):
    return (now or datetime.now()).strftime(FMT)


def create_series(con, story_path, first_release: datetime, every_hours: float = 24, platforms=PLATFORMS) -> int:
    story = story_mod.load(story_path)
    path = Path(story_path).resolve()
    try:
        path = path.relative_to(ROOT)  # portable between machines
    except ValueError:
        pass
    with con:
        sid = con.execute("INSERT INTO series(story_path, platforms, created_at) VALUES (?,?,?)",
                          (str(path), ",".join(platforms), now_str())).lastrowid
        for level in range(story_mod.depth(story)):
            con.execute("INSERT INTO releases VALUES (?,?,?)",
                        (sid, level, (first_release + timedelta(hours=every_hours * level)).strftime(FMT)))
    return sid


def load_story(row):
    path = Path(row["story_path"])
    return story_mod.load(path if path.is_absolute() else ROOT / path)


def video_path(story, episode_id) -> Path:
    return out_dir() / story["id"] / f"{episode_id}.mp4"


def tally(con, series_id, episode_id, story, log) -> dict:
    """Fetch comments for every posted copy of the episode, store and sum the votes."""
    options = story["episodes"][episode_id]["options"]
    total = {"A": 0, "B": 0}
    for p in con.execute("SELECT * FROM posts WHERE series_id=? AND episode_id=? AND status='posted'", (series_id, episode_id)).fetchall():
        try:
            counts = votes.count(get(p["platform"]).comments(p["remote_id"]), options)
        except Exception as e:  # one platform failing must not block the others
            log.append(f"[{p['platform']}] Kommentare nicht lesbar: {e}")
            row = con.execute("SELECT a, b FROM votes WHERE series_id=? AND episode_id=? AND platform=?",
                              (series_id, episode_id, p["platform"])).fetchone()
            counts = {"A": row["a"], "B": row["b"]} if row else {"A": 0, "B": 0}
        else:
            with con:
                con.execute("INSERT OR REPLACE INTO votes VALUES (?,?,?,?,?,?)",
                            (series_id, episode_id, p["platform"], counts["A"], counts["B"], now_str()))
        total["A"] += counts["A"]
        total["B"] += counts["B"]
    return total


def decide(con, series_id, level, story, log):
    """Episode for this level: start, manual choice (already stored), or vote winner of the previous level."""
    row = con.execute("SELECT episode_id FROM decisions WHERE series_id=? AND level=?", (series_id, level)).fetchone()
    if row:
        return row["episode_id"]
    if level == 0:
        episode, how = story["start"], "Start"
    else:
        prev = con.execute("SELECT episode_id FROM decisions WHERE series_id=? AND level=?", (series_id, level - 1)).fetchone()
        if not prev:
            return None
        ep = story["episodes"][prev["episode_id"]]
        if ep.get("ending"):
            return None
        counts = tally(con, series_id, prev["episode_id"], story, log)
        choice = votes.winner(counts, story.get("default_option", "A"))
        episode, how = ep["options"][choice]["next"], f"Stimmen A:{counts['A']} B:{counts['B']} -> {choice}"
    with con:
        con.execute("INSERT INTO decisions VALUES (?,?,?,?,?)", (series_id, level, episode, how, now_str()))
    log.append(f"Serie {series_id} Ebene {level}: {episode} ({how})")
    return episode


def caption_for(con, series_id, story, episode_id, platform, next_release):
    row = con.execute("SELECT title, text FROM captions WHERE series_id=? AND episode_id=? AND platform=?",
                      (series_id, episode_id, platform)).fetchone()
    if row:
        return {"title": row["title"], "text": row["text"], "hashtags": []}
    nice = None
    if next_release:  # English audience: show the PC's local time with its UTC offset, e.g. "Dec 20, 18:00 (UTC+1)"
        dt = datetime.strptime(next_release, FMT).astimezone()
        nice = f"{dt:%b %d, %H:%M} (UTC{int(dt.utcoffset().total_seconds() // 3600):+d})"
    return captions.build(story, episode_id, platform, nice)


def publish(con, series, story, episode_id, level, render, log, now):
    sid = series["id"]
    path = video_path(story, episode_id)
    nxt = con.execute("SELECT release_at FROM releases WHERE series_id=? AND level=?", (sid, level + 1)).fetchone()
    for platform in [p for p in series["platforms"].split(",") if p]:
        if con.execute("SELECT 1 FROM posts WHERE series_id=? AND episode_id=? AND platform=?", (sid, episode_id, platform)).fetchone():
            continue  # already posted, failed or in progress: never post twice automatically
        if not path.exists():
            log.append(f"Rendere {story['id']}/{episode_id} ...")
            render(story, episode_id, path)
        caption = caption_for(con, sid, story, episode_id, platform, nxt["release_at"] if nxt else None)
        with con:
            post_id = con.execute("INSERT INTO posts(series_id, episode_id, platform, status) VALUES (?,?,?, 'uploading')",
                                  (sid, episode_id, platform)).lastrowid
        try:
            remote_id = get(platform).upload(path, caption)
        except Exception as e:
            with con:
                con.execute("UPDATE posts SET status='failed', error=? WHERE id=?", (str(e)[:1000], post_id))
            log.append(f"[{platform}] {episode_id} FEHLER: {e}")
            continue
        with con:
            con.execute("UPDATE posts SET status='posted', remote_id=?, posted_at=? WHERE id=?",
                        (remote_id, now.isoformat(timespec="seconds"), post_id))
        log.append(f"[{platform}] {episode_id} gepostet: {remote_id}")


def must_wait(con, sid, prev_rel, rel, now) -> bool:
    """True while viewers still need voting time for the previous part, e.g. when the PC was off and
    several releases are overdue: half the planned gap, counted from when that part really went online."""
    if con.execute("SELECT 1 FROM decisions WHERE series_id=? AND level=?", (sid, rel["level"])).fetchone():
        return False  # already decided (manual choice or earlier run)
    first = con.execute("""SELECT MIN(p.posted_at) FROM posts p JOIN decisions d
        ON d.series_id = p.series_id AND d.episode_id = p.episode_id
        WHERE d.series_id=? AND d.level=? AND p.status='posted'""", (sid, prev_rel["level"])).fetchone()[0]
    if not first:
        return True  # previous part is online nowhere (failed / stuck upload): a human has to look first
    gap = datetime.strptime(rel["release_at"], FMT) - datetime.strptime(prev_rel["release_at"], FMT)
    return now < datetime.fromisoformat(first) + gap / 2


def poll_stats(con, now, log, max_age_min=STATS_EVERY_MIN):
    cutoff = (now - timedelta(minutes=max_age_min)).isoformat(timespec="seconds")
    rows = con.execute("""SELECT p.* FROM posts p WHERE p.status='posted' AND NOT EXISTS
        (SELECT 1 FROM stats s WHERE s.post_id = p.id AND s.fetched_at > ?)""", (cutoff,)).fetchall()
    for p in rows:
        try:
            s = get(p["platform"]).stats(p["remote_id"])
        except Exception as e:
            log.append(f"[{p['platform']}] Statistik nicht lesbar: {e}")
            continue
        with con:
            con.execute("INSERT INTO stats VALUES (?,?,?,?,?,?)", (p["id"], now.isoformat(timespec="seconds"),
                        s["views"], s["likes"], s["comments"], s["shares"]))
    with con:  # YouTube API policy: API data older than 30 days is deleted (see PRIVACY.md)
        con.execute("DELETE FROM stats WHERE fetched_at < ?", ((now - timedelta(days=30)).isoformat(timespec="seconds"),))


def run_once(con, now=None, render=render_episode) -> list:
    now = now or datetime.now()
    log = []
    for series in con.execute("SELECT * FROM series ORDER BY id").fetchall():
        try:
            story = load_story(series)
        except Exception as e:
            log.append(f"Serie {series['id']}: Story nicht ladbar: {e}")
            continue
        prev = None
        for rel in con.execute("SELECT * FROM releases WHERE series_id=? ORDER BY level", (series["id"],)).fetchall():
            if rel["release_at"] > now_str(now) or (prev and must_wait(con, series["id"], prev, rel, now)):
                break
            prev = rel
            episode = decide(con, series["id"], rel["level"], story, log)
            if not episode:
                break
            try:
                publish(con, series, story, episode, rel["level"], render, log, now)
            except Exception as e:  # e.g. rendering failed: report, keep the loop alive
                log.append(f"Serie {series['id']} {episode}: {e}")
                break
    poll_stats(con, now, log)
    return log


def loop(con, interval_s=60):
    print("Scheduler läuft (Strg+C beendet).")
    while True:
        for line in run_once(con):
            print(datetime.now().strftime("%H:%M:%S"), line, flush=True)
        time.sleep(interval_s)
