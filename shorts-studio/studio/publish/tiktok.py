"""TikTok Content Posting API (Direct Post or inbox draft) + Display API stats.

TikTok offers normal creators no API to read comment text, so comments() returns [] and
votes come from YouTube and Instagram (details: docs/research.md).
"""
import hashlib
import json
import os
import secrets
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests

from .. import TOKENS

API = "https://open.tiktokapis.com/v2"
TOKEN = TOKENS / "tiktok.json"
PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}/callback/"
SCOPES = "user.info.basic,video.publish,video.upload,video.list"
CHUNK = 10 * 1024 * 1024


def _app():
    key, secret = os.environ.get("TIKTOK_CLIENT_KEY"), os.environ.get("TIKTOK_CLIENT_SECRET")
    if not key or not secret:
        raise RuntimeError("TIKTOK_CLIENT_KEY und TIKTOK_CLIENT_SECRET in .env eintragen – siehe docs/platform-setup.md.")
    return key, secret


def _save(data):
    data["expires_at"] = time.time() + int(data.get("expires_in", 0)) - 60
    TOKEN.parent.mkdir(parents=True, exist_ok=True)
    tmp = TOKEN.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(TOKEN)  # atomic: the old refresh token is invalid once TikTok has rotated it


def _token_request(form):
    r = requests.post(f"{API}/oauth/token/", data=form, timeout=60,
                      headers={"Content-Type": "application/x-www-form-urlencoded"})
    data = r.json()
    if r.status_code >= 400 or "access_token" not in data:
        raise RuntimeError(f"TikTok-Login fehlgeschlagen: {data}")
    _save(data)
    return data


def pkce_pair():
    verifier = secrets.token_urlsafe(48)[:64]
    return verifier, hashlib.sha256(verifier.encode()).hexdigest()  # TikTok desktop wants hex, not base64url


def auth():
    """Browser login (Login Kit for Desktop, PKCE). Redirect URI must be registered in the TikTok app."""
    key, secret = _app()
    verifier, challenge = pkce_pair()
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": key, "scope": SCOPES, "response_type": "code", "redirect_uri": REDIRECT,
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256"})
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            result.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Fertig – du kannst dieses Fenster schließen.".encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Browser öffnet sich. Falls nicht: {url}")
    webbrowser.open(url)
    server.handle_request()
    server.server_close()
    if result.get("state", [""])[0] != state or "code" not in result:
        raise RuntimeError(f"TikTok-Login abgebrochen: {result.get('error_description', result)}")
    return _token_request({"client_key": key, "client_secret": secret, "code": result["code"][0],
                           "grant_type": "authorization_code", "redirect_uri": REDIRECT, "code_verifier": verifier})


def _access_token():
    if not TOKEN.exists():
        raise RuntimeError("Nicht angemeldet: zuerst `python -m studio auth tiktok` ausführen.")
    data = json.loads(TOKEN.read_text(encoding="utf-8"))
    if time.time() >= data.get("expires_at", 0):
        key, secret = _app()
        data = _token_request({"client_key": key, "client_secret": secret,
                               "grant_type": "refresh_token", "refresh_token": data["refresh_token"]})
    return data["access_token"]


def _post(path, body, token):
    r = requests.post(f"{API}{path}", json=body, timeout=60,
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"})
    data = r.json()
    if r.status_code >= 400 or data.get("error", {}).get("code", "ok") != "ok":
        raise RuntimeError(f"TikTok API {path}: {data.get('error', data)}")
    return data.get("data", {})


def chunks(size, chunk=CHUNK):
    """(chunk_size, count): one piece up to 64 MB, else 10 MB chunks with the rest in the last one."""
    if size <= 64 * 1024 * 1024:
        return size, 1
    return chunk, size // chunk


def upload(video_path, caption) -> str:
    token = _access_token()
    video_path = Path(video_path)
    size = video_path.stat().st_size
    chunk_size, count = chunks(size)
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk_size, "total_chunk_count": count}
    if os.environ.get("TIKTOK_MODE") == "inbox":  # draft in the TikTok app, the creator taps "post"
        init = _post("/post/publish/inbox/video/init/", {"source_info": source}, token)
    else:
        options = _post("/post/publish/creator_info/query/", {}, token).get("privacy_level_options", [])
        privacy = "PUBLIC_TO_EVERYONE" if "PUBLIC_TO_EVERYONE" in options else (options or ["SELF_ONLY"])[0]
        init = _post("/post/publish/video/init/", {"post_info": {
            "title": caption["text"][:2200], "privacy_level": privacy, "disable_comment": False,
            "disable_duet": False, "disable_stitch": False, "brand_content_toggle": False,
            "brand_organic_toggle": False, "is_aigc": True}, "source_info": source}, token)
    with video_path.open("rb") as f:
        for i in range(count):
            start = i * chunk_size
            end = size - 1 if i == count - 1 else start + chunk_size - 1
            f.seek(start)
            r = requests.put(init["upload_url"], data=f.read(end - start + 1), timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code >= 400:
                raise RuntimeError(f"TikTok-Upload Chunk {i}: {r.status_code} {r.text[:300]}")
    publish_id = init["publish_id"]
    for _ in range(60):  # status/fetch allows 30 requests per minute
        status = _post("/post/publish/status/fetch/", {"publish_id": publish_id}, token)
        if status.get("status") in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
            break
        if status.get("status") == "FAILED":
            raise RuntimeError(f"TikTok-Veröffentlichung fehlgeschlagen: {status.get('fail_reason')}")
        time.sleep(5)
    # shortcut: we keep the publish_id as remote id and resolve the post id in stats(); a slow moderation
    # just means stats stay empty for a while
    return publish_id


def comments(remote_id) -> list:
    return []  # no comment-read API for normal creators (Research API only)


def stats(remote_id) -> dict:
    token = _access_token()
    ids = _post("/post/publish/status/fetch/", {"publish_id": remote_id}, token).get("publicaly_available_post_id", [])
    if not ids:  # private, still in moderation, or still an inbox draft
        return {"views": 0, "likes": 0, "comments": 0, "shares": 0}
    r = requests.post(f"{API}/video/query/", params={"fields": "id,view_count,like_count,comment_count,share_count"},
                      json={"filters": {"video_ids": [str(ids[0])]}}, timeout=60,
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    videos = r.json().get("data", {}).get("videos", []) if r.ok else []
    v = videos[0] if videos else {}
    return {"views": v.get("view_count", 0), "likes": v.get("like_count", 0),
            "comments": v.get("comment_count", 0), "shares": v.get("share_count", 0)}
