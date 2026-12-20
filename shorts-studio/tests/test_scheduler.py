import json
from datetime import datetime, timedelta

from studio import db, scheduler
from conftest import STORY_PATH


def fake_render(story, episode_id, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fake mp4")
    return path


def test_full_vote_loop_offline(offline, tmp_path):
    con = db.connect(tmp_path / "s.db")
    t0 = datetime(2026, 12, 20, 18, 0)
    sid = scheduler.create_series(con, STORY_PATH, t0, 24, ["youtube", "instagram", "tiktok"])

    log = scheduler.run_once(con, now=t0 - timedelta(minutes=1), render=fake_render)
    assert not con.execute("SELECT * FROM posts").fetchall(), log  # nothing due yet

    scheduler.run_once(con, now=t0 + timedelta(minutes=1), render=fake_render)
    posted = con.execute("SELECT episode_id, platform, status FROM posts").fetchall()
    assert {(p["episode_id"], p["status"]) for p in posted} == {("e1", "posted")} and len(posted) == 3

    # viewers vote (YouTube + Instagram copies); TikTok gives no comments
    (offline / "dryrun_comments.json").write_text(json.dumps(
        {"dry-youtube-e1": ["B", "b!", "Option B", "A"], "dry-instagram-e1": ["🅱️", "A oder B?", "Secret cave below"]}))
    scheduler.run_once(con, now=t0 + timedelta(hours=24, minutes=1), render=fake_render)
    dec = con.execute("SELECT * FROM decisions WHERE series_id=? AND level=1", (sid,)).fetchone()
    assert dec["episode_id"] == "e2b" and "A:1 B:5" in dec["how"]
    assert {p["episode_id"] for p in con.execute("SELECT episode_id FROM posts")} == {"e1", "e2b"}

    # idempotent: running again posts nothing new
    before = con.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    scheduler.run_once(con, now=t0 + timedelta(hours=24, minutes=5), render=fake_render)
    assert con.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == before
    lines = (offline / "dryrun.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 6 and "Comment A or B" in json.loads(lines[0])["caption"]["text"]

    # no comments on e2b -> tie -> default option A -> e3ba; after the ending nothing more happens
    scheduler.run_once(con, now=t0 + timedelta(hours=48, minutes=1), render=fake_render)
    scheduler.run_once(con, now=t0 + timedelta(hours=96), render=fake_render)
    assert [r["episode_id"] for r in con.execute("SELECT episode_id FROM decisions ORDER BY level")] == ["e1", "e2b", "e3ba"]
    assert con.execute("SELECT COUNT(*) FROM stats").fetchone()[0] > 0


def test_manual_override_wins(offline, tmp_path):
    con = db.connect(tmp_path / "s.db")
    t0 = datetime(2026, 12, 20, 18, 0)
    sid = scheduler.create_series(con, STORY_PATH, t0, 24, ["youtube"])
    scheduler.run_once(con, now=t0, render=fake_render)
    (offline / "dryrun_comments.json").write_text(json.dumps({"e1": ["A", "A", "A"]}))
    con.execute("INSERT INTO decisions VALUES (?, 1, 'e2b', 'manuell -> B', 'x')", (sid,))
    con.commit()
    scheduler.run_once(con, now=t0 + timedelta(hours=24), render=fake_render)
    assert con.execute("SELECT episode_id FROM posts WHERE episode_id='e2b'").fetchone()


def test_failed_upload_is_not_retried(offline, tmp_path, monkeypatch):
    con = db.connect(tmp_path / "s.db")
    t0 = datetime(2026, 12, 20, 18, 0)
    scheduler.create_series(con, STORY_PATH, t0, 24, ["youtube"])
    calls = []

    class Broken:
        def upload(self, path, caption):
            calls.append(path)
            raise ConnectionError("Netz weg")

    monkeypatch.setattr(scheduler, "get", lambda platform: Broken())
    scheduler.run_once(con, now=t0, render=fake_render)
    scheduler.run_once(con, now=t0 + timedelta(minutes=1), render=fake_render)
    row = con.execute("SELECT status, error FROM posts").fetchone()
    assert row["status"] == "failed" and "Netz weg" in row["error"]
    assert len(calls) == 1


def test_overdue_levels_still_get_voting_time(offline, tmp_path):
    """PC was off for days: part 2 must not follow part 1 within the same minute."""
    con = db.connect(tmp_path / "s.db")
    t0 = datetime(2026, 12, 20, 18, 0)
    scheduler.create_series(con, STORY_PATH, t0, 24, ["youtube"])
    late = t0 + timedelta(hours=60)  # all three releases are overdue
    scheduler.run_once(con, now=late, render=fake_render)
    scheduler.run_once(con, now=late + timedelta(minutes=1), render=fake_render)
    assert [r[0] for r in con.execute("SELECT episode_id FROM posts")] == ["e1"]
    scheduler.run_once(con, now=late + timedelta(hours=12), render=fake_render)
    assert con.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 2


def test_stats_older_than_30_days_are_deleted(offline, tmp_path):
    con = db.connect(tmp_path / "s.db")
    t0 = datetime(2026, 12, 20, 18, 0)
    scheduler.create_series(con, STORY_PATH, t0, 24, ["youtube"])
    scheduler.run_once(con, now=t0 + timedelta(minutes=1), render=fake_render)
    con.execute("INSERT INTO stats VALUES (1, '2026-11-01T00:00:00', 1, 0, 0, 0)")
    scheduler.poll_stats(con, t0 + timedelta(hours=1), [])
    assert [r[0] for r in con.execute("SELECT fetched_at FROM stats")] and \
        not con.execute("SELECT 1 FROM stats WHERE fetched_at < '2026-11-20'").fetchall()
