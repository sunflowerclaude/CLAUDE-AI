"""Instagram Reels upload (Instagram Graph API, resumable upload of a local file).

Secrets: IG_USER_ID, IG_ACCESS_TOKEN   (optional: IG_GRAPH_VERSION, default v23.0)
"""
import os
import time

import requests


def upload(video_path, caption, share_to_feed=True):
    ver = os.environ.get("IG_GRAPH_VERSION", "v23.0")
    user, token = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    g = f"https://graph.facebook.com/{ver}"

    r = requests.post(f"{g}/{user}/media", timeout=60, data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption,
        "share_to_feed": "true" if share_to_feed else "false", "access_token": token})
    _check(r)
    container = r.json()["id"]
    upload_uri = r.json().get("uri") or f"https://rupload.facebook.com/ig-api-upload/{ver}/{container}"

    size = os.path.getsize(video_path)
    with open(video_path, "rb") as f:
        up = requests.post(upload_uri, data=f, timeout=1800, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)})
    _check(up)

    for _ in range(90):  # Instagram processes the video before it can be published
        s = requests.get(f"{g}/{container}", params={"fields": "status_code,status", "access_token": token}, timeout=60)
        _check(s)
        code = s.json().get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram processing failed: {s.json()}")
        time.sleep(10)
    else:
        raise RuntimeError("Instagram processing timed out")

    p = requests.post(f"{g}/{user}/media_publish", data={"creation_id": container, "access_token": token}, timeout=60)
    _check(p)
    media = p.json()["id"]
    link = requests.get(f"{g}/{media}", params={"fields": "permalink", "access_token": token}, timeout=60)
    return link.json().get("permalink", f"instagram media id {media}")


def _check(r):
    if not r.ok:
        raise RuntimeError(f"Instagram API {r.status_code}: {r.text[:500]}")
