"""Auto-edit talking/reaction clips into Shorts and post them to YouTube, Instagram and TikTok."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(__file__).resolve().parent / "fonts"


def load_config(path=None):
    with open(path or ROOT / "config.yaml") as f:
        return yaml.safe_load(f)
