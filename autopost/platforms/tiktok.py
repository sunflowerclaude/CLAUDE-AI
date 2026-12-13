"""TikTok upload (Content Posting API, FILE_UPLOAD).

Secrets: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN
Until TikTok audits your app, direct posts are forced to private (SELF_ONLY).
mode "draft" sends the video to your TikTok inbox instead, to finish and post in the app.
"""
import math
import os
import time

import requests

API = "https://open.tiktokapis.com/v2"


def _access_token():
    r = requests.post(f"{API}/oauth/token/", timeout=60, data={
        "client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": os.environ["TIKTOK_REFRESH_TOKEN"]})
    r.raise_for_status()
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"TikTok token refresh failed: {data}")
    return data["access_token"]


def _post(path, token, body):
    r = requests.post(f"{API}{path}", json=body, timeout=60,
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"})
    data = r.json()
    if not r.ok or data.get("error", {}).get("code", "ok") != "ok":
        raise RuntimeError(f"TikTok API {path}: {data}")
    return data["data"]


def upload(video_path, caption, mode="direct", privacy="PUBLIC_TO_EVERYONE"):
    token = _access_token()
    size = os.path.getsize(video_path)
    chunk = size if size <= 64 * 1024 * 1024 else 10 * 1024 * 1024
    count = max(1, size // chunk)  # the last chunk absorbs the remainder
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}

    if mode == "draft":
        init = _post("/post/publish/inbox/video/init/", token, {"source_info": source})
    else:
        info = _post("/post/publish/creator_info/query/", token, {})
        options = info.get("privacy_level_options", [])
        if privacy not in options:
            print(f"[tiktok] privacy {privacy} not allowed for this app/account (allowed: {options}); using {options[0] if options else 'SELF_ONLY'}")
            privacy = options[0] if options else "SELF_ONLY"
        init = _post("/post/publish/video/init/", token, {
            "post_info": {"title": caption[:2200], "privacy_level": privacy, "disable_comment": False,
                          "disable_duet": False, "disable_stitch": False, "video_cover_timestamp_ms": 1000},
            "source_info": source})

    with open(video_path, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            data = f.read(end - start + 1)
            r = requests.put(init["upload_url"], data=data, timeout=1800, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok chunk upload failed: {r.status_code} {r.text[:300]}")

    pid = init["publish_id"]
    for _ in range(60):
        st = _post("/post/publish/status/fetch/", token, {"publish_id": pid})
        status = st.get("status")
        if status in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
            return f"TikTok {status.lower().replace('_', ' ')} (publish id {pid}, privacy {privacy if mode != 'draft' else 'draft'})"
        if status == "FAILED":
            raise RuntimeError(f"TikTok publish failed: {st}")
        time.sleep(5)
    return f"TikTok still processing (publish id {pid})"
