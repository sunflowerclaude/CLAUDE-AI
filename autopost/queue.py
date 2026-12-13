"""Hand an edited video to the GitHub Actions poster (where the account secrets live).

    python -m autopost.queue out/<clip>/        -> uploads to the 'autopost-queue' release and starts the workflow
Needs the GitHub CLI (gh), logged in with access to this repo.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

TAG = "autopost-queue"


def gh(*args, check=True):
    return subprocess.run(["gh", *args], check=check, capture_output=True, text=True)


def repo():
    url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True, check=True).stdout
    return url.strip().removesuffix(".git").split("github.com")[-1].lstrip("/:").split("/git/")[-1]


def queue(out_dir, ref="main"):
    out_dir = Path(out_dir)
    info = json.loads((out_dir / "post.json").read_text())
    video = out_dir / info["video"]
    r = repo()
    item = f"{int(time.time())}"
    rel = gh("api", f"repos/{r}/releases/tags/{TAG}", check=False)
    if rel.returncode != 0:
        rel = gh("api", f"repos/{r}/releases", "-f", f"tag_name={TAG}", "-f", "name=Autopost queue",
                 "-f", "body=Temporary storage for videos waiting to be posted. Assets are deleted after posting.",
                 "-F", "prerelease=true")
    rid = json.loads(rel.stdout)["id"]
    for path, name in ((video, f"{item}.mp4"), (out_dir / "post.json", f"{item}.json")):
        ctype = "video/mp4" if name.endswith(".mp4") else "application/json"
        gh("api", "-X", "POST", f"https://uploads.github.com/repos/{r}/releases/{rid}/assets?name={name}",
           "-H", f"Content-Type: {ctype}", "--input", str(path))
    gh("api", "-X", "POST", f"repos/{r}/actions/workflows/autopost.yml/dispatches",
       "-f", f"ref={ref}", "-f", f"inputs[item]={item}")
    print(f"[queue] queued {video.name} as item {item}; posting runs at https://github.com/{r}/actions")
    return item


if __name__ == "__main__":
    for d in sys.argv[1:]:
        queue(d)
