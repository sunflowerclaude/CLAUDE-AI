# CLAUDE-AI · Autopost

Send a raw talking/reaction clip → get a fast, high-energy vertical Short → posted to
**YouTube Shorts, Instagram Reels and TikTok** automatically.

## What the edit does
- **Jump cuts**: removes pauses longer than 0.28s and "um/uh", but keeps laughs and screams
- **Hook title** for the first 2.6s (white line + yellow line, pops in with a sound)
- **Big word-by-word captions** (Poppins ExtraBold, the active word highlighted yellow/green)
- **Punch-in zooms**: every other cut zooms in 12%, long lines slowly creep in, and every cut gets a small zoom pulse
- **Big moments**: the loudest reactions get a hard zoom, a camera shake and a bass boom
- **Whip transitions** with a whoosh on 2 cuts (sound effects stay sparse on purpose)
- Landscape clips sit on a blurred 9:16 background, portrait clips fill the screen
- Loudness normalized to −14 LUFS, 1080×1920, 30fps, H.264
- AI-written title, captions and hashtags for each platform (name your file like
  `I tried the spiciest chip.mp4` to steer the title)

All sound effects are synthesized in code and the font is open source (OFL), so there are no copyright issues.

## Use
```bash
pip install -r requirements.txt            # plus ffmpeg
python -m autopost.edit inbox/clip.mp4     # -> out/clip/clip - Shorts Edit.mp4 + post.json
python -m autopost.post out/clip/*.mp4 out/clip/post.json --dry-run   # preview captions
python -m autopost.queue out/clip/         # post it (runs in GitHub Actions with your secrets)
```
Tweak the style and posting options in [`config.yaml`](config.yaml).
First-time account setup: **[SETUP.md](SETUP.md)**.
