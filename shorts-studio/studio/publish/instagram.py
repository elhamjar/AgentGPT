"""Instagram Graph API: Reels via resumable upload to rupload.facebook.com (no public hosting needed).

Needs IG_ACCESS_TOKEN and IG_USER_ID in .env (setup: docs/platform-setup.md).
"""
import os
import time
from pathlib import Path

import requests

API_VERSION = "v25.0"
POLL_S, POLL_MAX = 10, 90   # container processing: up to 15 minutes


def _graph():
    return f"https://{os.environ.get('IG_GRAPH_HOST', 'graph.facebook.com')}/{API_VERSION}"


def _token():
    # shortcut: token is not auto-refreshed (60 days); call refresh_access_token here once that gets annoying
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token or not os.environ.get("IG_USER_ID"):
        raise RuntimeError("IG_ACCESS_TOKEN und IG_USER_ID in .env eintragen – siehe docs/platform-setup.md.")
    return token


def _check(r):
    if r.status_code >= 400:
        raise RuntimeError(f"Instagram API {r.status_code}: {r.text[:400]}")
    return r.json()


def upload(video_path, caption) -> str:
    token, user = _token(), os.environ["IG_USER_ID"]
    video_path = Path(video_path)
    init = _check(requests.post(f"{_graph()}/{user}/media", timeout=60, data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption["text"],
        "share_to_feed": "true", "access_token": token}))
    container = init["id"]
    with video_path.open("rb") as f:
        _check(requests.post(init["uri"], data=f, timeout=600, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(video_path.stat().st_size)}))
    for _ in range(POLL_MAX):
        status = _check(requests.get(f"{_graph()}/{container}", timeout=60,
                                     params={"fields": "status_code,status", "access_token": token}))
        if status.get("status_code") == "FINISHED":
            break
        if status.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram-Verarbeitung fehlgeschlagen: {status}")
        time.sleep(POLL_S)
    else:
        raise RuntimeError("Instagram-Verarbeitung dauert zu lange (Container nicht FINISHED).")
    return _check(requests.post(f"{_graph()}/{user}/media_publish", timeout=60,
                                data={"creation_id": container, "access_token": token}))["id"]


def comments(remote_id) -> list:
    url, params, out = f"{_graph()}/{remote_id}/comments", {"fields": "text", "limit": 50, "access_token": _token()}, []
    for _ in range(40):  # shortcut: max 2000 comments, raise for huge posts
        data = _check(requests.get(url, params=params, timeout=60))
        out += [c.get("text", "") for c in data.get("data", [])]
        url, params = data.get("paging", {}).get("next"), None
        if not url:
            break
    return out


def stats(remote_id) -> dict:
    token = _token()
    media = _check(requests.get(f"{_graph()}/{remote_id}", timeout=60,
                                params={"fields": "like_count,comments_count", "access_token": token}))
    insights = _check(requests.get(f"{_graph()}/{remote_id}/insights", timeout=60,
                                   params={"metric": "views,shares", "access_token": token}))
    values = {m["name"]: m["values"][0]["value"] if m.get("values") else m.get("total_value", {}).get("value", 0)
              for m in insights.get("data", [])}
    return {"views": int(values.get("views", 0)), "likes": int(media.get("like_count", 0)),
            "comments": int(media.get("comments_count", 0)), "shares": int(values.get("shares", 0))}
