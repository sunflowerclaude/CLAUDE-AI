"""Hook title, titles, captions and hashtags for each platform."""
from . import groq

SYSTEM = """You write packaging for short vertical videos (YouTube Shorts, TikTok, Instagram Reels)
in a high-energy, curiosity-driven style. Be punchy but honest: never promise something the clip
doesn't show. Reply with JSON only, with these keys:
  hook_line1: 1-4 words, the situation/fact (shown in white on screen)
  hook_line2: 1-4 words, the tease/question (shown in yellow on screen)
  youtube_title: max 70 characters, no hashtags
  description: 1-2 short sentences
  tiktok_caption: max 120 characters, may include 1-2 emojis, no hashtags
  instagram_caption: max 150 characters, may include 1-2 emojis, no hashtags
  hashtags: 3-5 relevant hashtags, each starting with #"""


def fallback(transcript):
    words = transcript.split()
    first = " ".join(words[:8]) or "Watch this"
    return {"hook_line1": " ".join(words[:3]) or "WAIT FOR IT", "hook_line2": "WAIT FOR IT",
            "youtube_title": first[:70], "description": transcript[:200],
            "tiktok_caption": first, "instagram_caption": first, "hashtags": []}


def generate(transcript, title_hint=None):
    user = f"Transcript of the clip:\n{transcript[:4000]}"
    if title_hint:
        user += f"\n\nThe creator named the file: {title_hint!r} - use it as a strong hint for the topic/title."
    try:
        m = groq.chat_json(SYSTEM, user)
        base = fallback(transcript)
        base.update({k: v for k, v in m.items() if v})
        return base
    except Exception as e:  # never block a post on packaging
        print(f"[metadata] AI packaging failed ({e}); using transcript-based fallback")
        return fallback(transcript)


def for_platforms(meta, cfg_post):
    tags = []
    for t in list(meta.get("hashtags", [])) + list(cfg_post.get("hashtags", [])):
        t = "#" + t.lstrip("#").replace(" ", "")
        if t.lower() not in [x.lower() for x in tags]:
            tags.append(t)
    tag_str = " ".join(tags)
    yt_title = meta["youtube_title"][:90]
    if "#shorts" not in yt_title.lower():
        yt_title = f"{yt_title} #Shorts"
    return {
        "youtube": {"title": yt_title[:100], "description": f"{meta['description']}\n\n{tag_str}"},
        "instagram": {"caption": f"{meta['instagram_caption']}\n\n{tag_str}"[:2200]},
        "tiktok": {"caption": f"{meta['tiktok_caption']} {tag_str}"[:2200]},
    }
