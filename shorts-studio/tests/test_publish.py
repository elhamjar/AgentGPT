import hashlib

import pytest

from studio.publish import get, instagram, tiktok


class Resp:
    def __init__(self, data, status=200):
        self._data, self.status_code, self.text, self.ok = data, status, str(data), status < 400

    def json(self):
        return self._data


def test_instagram_resumable_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("IG_USER_ID", "17840000")
    monkeypatch.setattr(instagram, "POLL_S", 0)
    video = tmp_path / "e1.mp4"
    video.write_bytes(b"x" * 1234)
    calls = []

    def post(url, data=None, headers=None, timeout=None):
        calls.append(("POST", url, data if isinstance(data, dict) else None, headers))
        if url.endswith("/17840000/media"):
            return Resp({"id": "C1", "uri": "https://rupload.facebook.com/ig-api-upload/v25.0/C1"})
        if url.startswith("https://rupload"):
            return Resp({"success": True})
        if url.endswith("/media_publish"):
            return Resp({"id": "M1"})
        raise AssertionError(url)

    states = iter(["IN_PROGRESS", "FINISHED"])
    monkeypatch.setattr(instagram.requests, "post", post)
    monkeypatch.setattr(instagram.requests, "get", lambda url, params=None, timeout=None: Resp({"status_code": next(states)}))

    assert instagram.upload(video, {"text": "Hallo #Reels"}) == "M1"
    init = calls[0][2]
    assert init["media_type"] == "REELS" and init["upload_type"] == "resumable"
    up_headers = calls[1][3]
    assert up_headers["Authorization"] == "OAuth tok" and up_headers["file_size"] == "1234" and up_headers["offset"] == "0"
    assert calls[2][2]["creation_id"] == "C1"


def test_instagram_error_is_raised(monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("IG_USER_ID", "1")
    monkeypatch.setattr(instagram.requests, "get", lambda *a, **k: Resp({"error": {"message": "bad"}}, 400))
    with pytest.raises(RuntimeError, match="400"):
        instagram.comments("M1")


def test_tiktok_chunks_and_pkce():
    assert tiktok.chunks(5_000_000) == (5_000_000, 1)
    size = 150 * 1024 * 1024 + 123
    chunk, count = tiktok.chunks(size)
    assert count == size // chunk and size - chunk * (count - 1) < 2 * chunk  # remainder goes into the last chunk
    verifier, challenge = tiktok.pkce_pair()
    assert challenge == hashlib.sha256(verifier.encode()).hexdigest() and 43 <= len(verifier) <= 128
    assert tiktok.comments("x") == []


def test_dry_run_switch(offline):
    p = get("youtube")
    rid = p.upload(offline / "e1.mp4", {"title": "t", "text": "x"})
    assert rid == "dry-youtube-e1" and (offline / "dryrun.jsonl").exists()
    assert set(p.stats(rid)) == {"views", "likes", "comments", "shares"}
