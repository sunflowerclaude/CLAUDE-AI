"""YouTube Shorts upload (YouTube Data API v3, resumable upload).

Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
"""
import os

import requests


def _access_token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=60)
    r.raise_for_status()
    return r.json()["access_token"]


def upload(video_path, title, description, privacy="public", category_id="24"):
    token = _access_token()
    size = os.path.getsize(video_path)
    body = {"snippet": {"title": title, "description": description, "categoryId": category_id},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos",
                      params={"uploadType": "resumable", "part": "snippet,status"},
                      headers={"Authorization": f"Bearer {token}", "X-Upload-Content-Type": "video/mp4",
                               "X-Upload-Content-Length": str(size)}, json=body, timeout=60)
    r.raise_for_status()
    with open(video_path, "rb") as f:
        up = requests.put(r.headers["Location"], data=f, timeout=1800,
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4",
                                   "Content-Length": str(size)})
    up.raise_for_status()
    vid = up.json()["id"]
    return f"https://youtube.com/shorts/{vid}"
