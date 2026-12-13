"""Big bold word-highlight captions + hook title as an ASS subtitle file (burned in by ffmpeg/libass)."""
from .plan import FILLERS, norm

YELLOW, GREEN, WHITE = "&H000AD6FF&", "&H0036E85A&", "&H00FFFFFF&"

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Poppins ExtraBold,108,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,0,0,1,10,4,5,50,50,0,1
Style: Hook,Poppins ExtraBold,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,0,0,1,8,4,8,50,50,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(t):
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def esc(text):
    return text.replace("\\", "").replace("{", "(").replace("}", ")").upper()


def remap_words(words, segs, fps):
    """Move source-time words onto the edited timeline; drop words that were cut."""
    out = []
    for w in words:
        if norm(w["word"]) in FILLERS:
            continue
        mid = (w["start"] + w["end"]) / 2
        for s in segs:
            a, b = s["src_a"] / fps, s["src_b"] / fps
            if a <= mid < b:
                off = s["out_start"] - a
                out.append({"word": w["word"], "start": max(w["start"], a) + off,
                            "end": min(w["end"], b) + off})
                break
    return out


def group(words, max_words=3, max_chars=18):
    groups, cur = [], []
    for w in words:
        text = " ".join(x["word"] for x in cur + [w])
        gap = w["start"] - cur[-1]["end"] if cur else 0
        if cur and (len(cur) >= max_words or len(text) > max_chars or gap > 0.45
                    or cur[-1]["word"][-1:] in ".?!,"):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def build_ass(words, hook_lines, hook_seconds, total, caption_y, max_words=3):
    lines = [HEADER]
    # Hook title: white line + yellow line, pop in with overshoot, fade out.
    if hook_lines:
        l1, l2 = (hook_lines + [""])[:2]
        txt = esc(l1) + (r"\N{\c" + YELLOW + "}" + esc(l2) if l2 else "")
        anim = r"{\an8\pos(540,230)\fscx0\fscy0\t(0,160,\fscx112\fscy112)\t(160,240,\fscx100\fscy100)\fad(0,150)}"
        lines.append(f"Dialogue: 2,{ts(0)},{ts(min(hook_seconds, total))},Hook,,0,0,0,,{anim}{txt}")

    groups = group(words, max_words)
    for gi, g in enumerate(groups):
        accent = YELLOW if gi % 2 == 0 else GREEN
        g_end = groups[gi + 1][0]["start"] if gi + 1 < len(groups) else g[-1]["end"] + 0.4
        g_end = min(g_end, g[-1]["end"] + 0.6, total)
        for wi, w in enumerate(g):
            start = w["start"]
            end = g[wi + 1]["start"] if wi + 1 < len(g) else g_end
            if end <= start:
                continue
            parts = []
            for j, x in enumerate(g):
                t = esc(x["word"])
                if j == wi:
                    parts.append(r"{\c" + accent + r"\fscx110\fscy110}" + t + r"{\c" + WHITE + r"\fscx100\fscy100}")
                else:
                    parts.append(t)
            pop = r"\fscx80\fscy80\t(0,90,\fscx100\fscy100)" if wi == 0 else ""
            lines.append(f"Dialogue: 1,{ts(start)},{ts(end)},Cap,,0,0,0,,"
                         f"{{\\an5\\pos(540,{caption_y}){pop}}}" + " ".join(parts))
    return "\n".join(lines) + "\n"
