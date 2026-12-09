"""Uploads to YouTube with the Data API (refresh token stored as a GitHub secret)."""
import re
import time

import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.force-ssl"]


def _service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    if not (config.YT_CLIENT_ID and config.YT_CLIENT_SECRET and config.YT_REFRESH_TOKEN):
        raise SystemExit("YouTube secrets missing (YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN)")
    creds = Credentials(None, refresh_token=config.YT_REFRESH_TOKEN, client_id=config.YT_CLIENT_ID,
                        client_secret=config.YT_CLIENT_SECRET,
                        token_uri="https://oauth2.googleapis.com/token")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _clean(s, limit):
    s = re.sub(r"[<>]", "", s or "").strip()
    return s[:limit]


def _tags(tags):
    out, total = [], 0
    for t in tags:
        t = re.sub(r"[<>,#\"]", "", t).strip()
        if t and total + len(t) + 2 < 480:
            out.append(t)
            total += len(t) + 2
    return out


def upload(video, title, description, tags, category, thumbnail=None, comment=None):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    yt = _service()
    body = {
        "snippet": {"title": _clean(title, 100), "description": _clean(description, 4900),
                    "tags": _tags(tags), "categoryId": category, "defaultLanguage": "en",
                    "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": config.PRIVACY, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": False, "embeddable": True},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=8 * 1024 * 1024,
                                                        resumable=True, mimetype="video/mp4"))
    resp, tries = None, 0
    while resp is None:
        try:
            status, resp = req.next_chunk()
            if status:
                print(f"    upload {int(status.progress() * 100)}%")
        except HttpError as e:
            tries += 1
            if e.resp.status in (500, 502, 503, 504) and tries < 6:
                time.sleep(5 * tries)
                continue
            raise
    vid = resp["id"]
    print(f"  [upload] https://youtu.be/{vid} ({config.PRIVACY})")
    if thumbnail:
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumbnail))).execute()
        except HttpError as e:
            print(f"  [upload] thumbnail skipped (verify your channel by phone to allow custom thumbnails): {e.reason}")
    if comment:
        try:
            yt.commentThreads().insert(part="snippet", body={"snippet": {
                "videoId": vid, "topLevelComment": {"snippet": {"textOriginal": comment}}}}).execute()
        except HttpError as e:
            print(f"  [upload] comment skipped (token needs youtube.force-ssl scope): {e.reason}")
    return vid


def update_description(vid, title, description, tags, category):
    """Rewrites a video's description (used to cross-link the long video and the Short
    after both were uploaded at the same time)."""
    yt = _service()
    yt.videos().update(part="snippet", body={"id": vid, "snippet": {
        "title": _clean(title, 100), "description": _clean(description, 4900),
        "tags": _tags(tags), "categoryId": category, "defaultLanguage": "en",
        "defaultAudioLanguage": "en"}}).execute()
