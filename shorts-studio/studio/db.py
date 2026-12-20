"""sqlite3 storage (tables: docs/architecture.md)."""
import sqlite3

from . import ROOT

SCHEMA = """
CREATE TABLE IF NOT EXISTS series(
  id INTEGER PRIMARY KEY, story_path TEXT NOT NULL,
  platforms TEXT NOT NULL DEFAULT 'youtube,instagram,tiktok', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS releases(
  series_id INTEGER NOT NULL REFERENCES series(id), level INTEGER NOT NULL, release_at TEXT NOT NULL,
  PRIMARY KEY(series_id, level));
CREATE TABLE IF NOT EXISTS decisions(
  series_id INTEGER NOT NULL REFERENCES series(id), level INTEGER NOT NULL, episode_id TEXT NOT NULL,
  how TEXT NOT NULL, decided_at TEXT NOT NULL, PRIMARY KEY(series_id, level));
CREATE TABLE IF NOT EXISTS posts(
  id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL REFERENCES series(id), episode_id TEXT NOT NULL,
  platform TEXT NOT NULL, status TEXT NOT NULL, remote_id TEXT, error TEXT, posted_at TEXT,
  UNIQUE(series_id, episode_id, platform));
CREATE TABLE IF NOT EXISTS captions(
  series_id INTEGER NOT NULL, episode_id TEXT NOT NULL, platform TEXT NOT NULL, title TEXT, text TEXT,
  PRIMARY KEY(series_id, episode_id, platform));
CREATE TABLE IF NOT EXISTS votes(
  series_id INTEGER NOT NULL, episode_id TEXT NOT NULL, platform TEXT NOT NULL, a INTEGER, b INTEGER,
  fetched_at TEXT, PRIMARY KEY(series_id, episode_id, platform));
CREATE TABLE IF NOT EXISTS stats(
  post_id INTEGER NOT NULL REFERENCES posts(id), fetched_at TEXT NOT NULL,
  views INTEGER, likes INTEGER, comments INTEGER, shares INTEGER);
"""


def connect(path=None) -> sqlite3.Connection:
    con = sqlite3.connect(str(path or ROOT / "studio.db"), timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")  # dashboard and scheduler may run at the same time
    con.executescript(SCHEMA)
    return con
