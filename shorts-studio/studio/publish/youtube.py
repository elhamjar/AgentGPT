"""YouTube Data API v3: resumable upload, comments, statistics (setup: docs/platform-setup.md)."""
from pathlib import Path

from .. import ROOT, TOKENS

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
CLIENT_SECRET = ROOT / "client_secret.json"
TOKEN = TOKENS / "youtube.json"


def auth():
    """One-time browser login; stores the refresh token in tokens/youtube.json."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    if not CLIENT_SECRET.exists():
        raise RuntimeError(f"{CLIENT_SECRET} fehlt – siehe docs/platform-setup.md (Google Cloud, OAuth-Client 'Desktop').")
    print("Starte Google-Anmeldung ...", flush=True)
    creds = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES).run_local_server(
        port=0, authorization_prompt_message="Öffnet sich kein Browser, diesen Link im Browser öffnen:\n{url}\n",
        success_message="Anmeldung fertig – dieses Fenster kann zu.")
    _save(creds)
    return creds


def _save(creds):
    TOKEN.parent.mkdir(parents=True, exist_ok=True)
    tmp = TOKEN.with_suffix(".tmp")
    tmp.write_text(creds.to_json(), encoding="utf-8")
    tmp.replace(TOKEN)


def _client():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    if not TOKEN.exists():
        raise RuntimeError("Nicht angemeldet: zuerst `python -m studio auth youtube` ausführen.")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        _save(creds)
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(video_path, caption) -> str:
    from googleapiclient.http import MediaFileUpload
    body = {
        "snippet": {"title": caption["title"], "description": caption["text"],
                    "tags": [t.lstrip("#") for t in caption.get("hashtags", [])],
                    "categoryId": "1", "defaultLanguage": "de", "defaultAudioLanguage": "de"},
        # not "made for kids": that would switch comments off and kill the vote
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False},
    }
    media = MediaFileUpload(str(Path(video_path)), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = _client().videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()  # the client retries transient chunk errors itself
    return response["id"]


def comments(remote_id) -> list:
    yt, out, token = _client(), [], None
    for _ in range(20):  # shortcut: max 2000 top-level comments, raise the page limit for huge videos
        r = yt.commentThreads().list(part="snippet", videoId=remote_id, maxResults=100,
                                     textFormat="plainText", pageToken=token).execute()
        out += [item["snippet"]["topLevelComment"]["snippet"]["textDisplay"] for item in r.get("items", [])]
        token = r.get("nextPageToken")
        if not token:
            break
    return out


def stats(remote_id) -> dict:
    items = _client().videos().list(part="statistics", id=remote_id).execute().get("items", [])
    s = items[0]["statistics"] if items else {}
    # the Data API has no share count (only the Analytics API does)
    return {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
            "comments": int(s.get("commentCount", 0)), "shares": 0}
