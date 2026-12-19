from datetime import datetime, timedelta

from studio import analytics, db


def test_score_relative_to_median():
    typical = analytics.score({"views": 1000, "likes": 30, "comments": 5, "shares": 5}, hours=10, median_vph=100)
    assert typical["vph"] == 100 and typical["engagement"] == 0.04
    assert typical["score"] == 1.0 and typical["label"] == "normal"
    viral = analytics.score({"views": 20000, "likes": 1500, "comments": 300, "shares": 200}, hours=10, median_vph=100)
    assert viral["label"] == "viral"
    assert analytics.score({"views": 0, "likes": 0, "comments": 0, "shares": 0}, 5, 100)["label"] == "schwach"


def test_table_uses_latest_stats(tmp_path):
    con = db.connect(tmp_path / "t.db")
    now = datetime(2026, 12, 20, 12, 0)
    con.execute("INSERT INTO series VALUES (1, 's.json', 'youtube', 'x')")
    con.execute("INSERT INTO posts VALUES (1, 1, 'e1', 'youtube', 'posted', 'v1', NULL, ?)", ((now - timedelta(hours=10)).isoformat(),))
    con.execute("INSERT INTO stats VALUES (1, '2026-12-20T01:00:00', 10, 1, 0, 0)")
    con.execute("INSERT INTO stats VALUES (1, '2026-12-20T11:00:00', 1000, 30, 5, 5)")
    rows = analytics.table(con, now)
    assert len(rows) == 1 and rows[0]["views"] == 1000 and rows[0]["score"] == 1.0
