"""Publishers: get(platform) returns an object with upload / comments / stats.

PUBLISH_DRY_RUN=1 replaces every platform with DryRun, so the full vote loop runs offline.
"""
import importlib
import json
import os
import zlib
from datetime import datetime
from pathlib import Path

from .. import out_dir

PLATFORMS = ("youtube", "instagram", "tiktok")


def dry_run() -> bool:
    return os.environ.get("PUBLISH_DRY_RUN") == "1"


def get(platform):
    if platform not in PLATFORMS:
        raise ValueError(f"Unbekannte Plattform: {platform}")
    return DryRun(platform) if dry_run() else importlib.import_module(f"{__name__}.{platform}")


class DryRun:
    """Logs uploads to output/dryrun.jsonl; comments come from output/dryrun_comments.json."""

    def __init__(self, platform):
        self.platform = platform

    def upload(self, video_path, caption) -> str:
        remote_id = f"dry-{self.platform}-{Path(video_path).stem}"
        log = out_dir() / "dryrun.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "platform": self.platform,
                                "remote_id": remote_id, "video": str(video_path), "caption": caption}, ensure_ascii=False) + "\n")
        return remote_id

    def comments(self, remote_id) -> list:
        path = out_dir() / "dryrun_comments.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        episode = remote_id.rsplit("-", 1)[-1]
        return list(data.get(remote_id, data.get(episode, [])))

    def stats(self, remote_id) -> dict:
        h = zlib.crc32(remote_id.encode())
        views = 500 + h % 20000
        return {"views": views, "likes": views * (3 + h % 9) // 100, "comments": len(self.comments(remote_id)),
                "shares": views * (h % 4) // 100}
