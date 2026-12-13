"""One-time login helper: run on YOUR computer to get refresh tokens, then save them as GitHub secrets.

    python -m autopost.auth youtube   (needs YT_CLIENT_ID / YT_CLIENT_SECRET in your shell)
    python -m autopost.auth tiktok    (needs TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET / TIKTOK_REDIRECT_URI)

It prints a link. Open it, approve, and when the browser lands on the redirect page
(it may show an error page - that's fine) copy the FULL address from the address bar and paste it here.
"""
import os
import secrets
import sys
import urllib.parse as up

import requests


def _code_from(url):
    q = up.parse_qs(up.urlparse(url.strip()).query)
    if "code" not in q:
        sys.exit(f"No ?code= in that URL: {q.get('error_description') or q}")
    return q["code"][0]


def youtube():
    cid, secret = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
    redirect = "http://localhost"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + up.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code", "access_type": "offline",
        "prompt": "consent", "scope": "https://www.googleapis.com/auth/youtube.upload"})
    print(f"\nOpen this link, sign in with the YouTube channel's Google account and approve:\n\n{url}\n")
    code = _code_from(input("Paste the full address you were sent to: "))
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "code": code, "client_id": cid, "client_secret": secret, "redirect_uri": redirect,
        "grant_type": "authorization_code"})
    r.raise_for_status()
    print("\nSave this as the GitHub secret YT_REFRESH_TOKEN:\n\n" + r.json()["refresh_token"])


def tiktok():
    key, secret, redirect = (os.environ["TIKTOK_CLIENT_KEY"], os.environ["TIKTOK_CLIENT_SECRET"],
                             os.environ["TIKTOK_REDIRECT_URI"])
    url = "https://www.tiktok.com/v2/auth/authorize/?" + up.urlencode({
        "client_key": key, "redirect_uri": redirect, "response_type": "code", "state": secrets.token_hex(8),
        "scope": "user.info.basic,video.publish,video.upload"})
    print(f"\nOpen this link, log in to TikTok and approve:\n\n{url}\n")
    code = up.unquote(_code_from(input("Paste the full address you were sent to: ")))
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": key, "client_secret": secret, "code": code, "grant_type": "authorization_code",
        "redirect_uri": redirect})
    data = r.json()
    if "refresh_token" not in data:
        sys.exit(f"TikTok said: {data}")
    print("\nSave this as the GitHub secret TIKTOK_REFRESH_TOKEN (valid ~1 year):\n\n" + data["refresh_token"])


if __name__ == "__main__":
    {"youtube": youtube, "tiktok": tiktok}[sys.argv[1] if len(sys.argv) > 1 else "youtube"]()
