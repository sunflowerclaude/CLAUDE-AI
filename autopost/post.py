"""Post an edited video to every enabled platform.

    python -m autopost.post "out/clip/clip - Shorts Edit.mp4" out/clip/post.json
    python -m autopost.post ... --dry-run          (show what would be posted)
"""
import argparse
import json
import os
import sys
import traceback

from . import load_config
from .platforms import instagram, tiktok, youtube

NEEDS = {"youtube": ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"],
         "instagram": ["IG_USER_ID", "IG_ACCESS_TOKEN"],
         "tiktok": ["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"]}


def post(video, meta_path, dry_run=False, only=None):
    cfg = load_config()["post"]
    meta = json.load(open(meta_path))["post"]
    results = {}
    for name in ("youtube", "instagram", "tiktok"):
        pc = cfg.get(name, {})
        if not pc.get("enabled", True) or (only and name not in only):
            continue
        missing = [k for k in NEEDS[name] if not os.environ.get(k)]
        if missing:
            results[name] = f"SKIPPED - missing secrets: {', '.join(missing)}"
            continue
        if dry_run:
            results[name] = f"DRY RUN - would post: {json.dumps(meta[name], ensure_ascii=False)[:200]}"
            continue
        try:
            if name == "youtube":
                results[name] = youtube.upload(video, meta[name]["title"], meta[name]["description"],
                                               pc.get("privacy", "public"), pc.get("category_id", "24"))
            elif name == "instagram":
                results[name] = instagram.upload(video, meta[name]["caption"], pc.get("share_to_feed", True))
            else:
                results[name] = tiktok.upload(video, meta[name]["caption"], pc.get("mode", "direct"),
                                              pc.get("privacy", "PUBLIC_TO_EVERYONE"))
        except Exception as e:
            traceback.print_exc()
            results[name] = f"FAILED - {e}"
    for k, v in results.items():
        print(f"{k:10s} {v}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"### {os.path.basename(video)}\n\n" + "".join(f"- **{k}**: {v}\n" for k, v in results.items()))
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("meta")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", nargs="*", choices=list(NEEDS))
    a = ap.parse_args()
    res = post(a.video, a.meta, a.dry_run, a.only)
    if any(v.startswith("FAILED") for v in res.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
