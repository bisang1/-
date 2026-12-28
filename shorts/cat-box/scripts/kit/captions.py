"""Big, outlined, sound-off-friendly captions at full resolution (1080x1920), cue timing, punch-ins,
YouTube Shorts safe zone and SRT export."""
import numpy as np
from PIL import Image, ImageDraw
from . import gfx

WHITE, YEL, RED, GRN, CYAN = (255, 255, 255), (255, 214, 60), (255, 86, 76), (110, 240, 130), (120, 230, 240)

# Shorts safe zone on 1080x1920 (keep text and key visuals inside):
# top 288px (search/menu), bottom 480px (title/channel), left 48px, right 192px (like/comment column).
SAFE = dict(x0=48, x1=888, y0=288, y1=1440)
SAFE_CX = (SAFE['x0'] + SAFE['x1']) // 2      # 468, not 540: the right edge is busier


class Cue:
    """lines: list of lines, each a list of (text, colour) segments, e.g. [[("그런데 ", WHITE), ("결제는?", RED)]]"""

    def __init__(self, start, end, lines, sfx='pop'):
        self.start, self.end, self.lines, self.sfx = start, end, lines, sfx

    @property
    def plain(self):
        return " ".join("".join(s for s, _ in seg) for seg in self.lines)


def current(cues, t):
    for c in cues:
        if c.start <= t < c.end:
            return c
    return None


def draw(d, lines, dt, cy=1325, size=72, pop_size=84, cx=SAFE_CX):
    """Draw centred caption lines onto a PIL ImageDraw (1080x1920). Pops bigger for ~2 frames on entry."""
    f = gfx.font('Galmuri11-Bold.ttf', pop_size if dt < 0.07 else size)
    lh = int(f.size * 1.35)
    y = cy - lh * len(lines) // 2
    for segs in lines:
        w = sum(f.getbbox(s)[2] for s, _ in segs)
        x = cx - w // 2
        for s, c in segs:
            d.text((x, y), s, font=f, fill=c, stroke_width=max(6, f.size // 8), stroke_fill=(0, 0, 0))
            x += f.getbbox(s)[2]
        y += lh


def check_widths(cues, size=72, limit=None):
    """Return cues whose longest line would not fit the safe width."""
    limit = limit or (SAFE['x1'] - SAFE['x0'] - 20)
    f = gfx.font('Galmuri11-Bold.ttf', size)
    bad = []
    for c in cues:
        for segs in c.lines:
            w = sum(f.getbbox(s)[2] for s, _ in segs)
            if w > limit:
                bad.append((c.plain, w))
    return bad


def punch(lo, t, cues, amount=0.05, dur=0.18):
    """Small zoom punch on every caption change = cheap pattern interrupt."""
    c = current(cues, t)
    if c is None or t - c.start > dur or c.start == 0:
        return lo
    s = 1 + amount * (1 - (t - c.start) / dur) ** 2
    return gfx.cam(lo, s)


def hud(d, label, sub=None, x=66, y=300, dot=None):
    """Small top-left status tag inside the safe zone (e.g. '결제 시도 중', 'STEP 2')."""
    fb = gfx.font('Galmuri11-Bold.ttf', 24)
    if dot:
        d.ellipse([x, y + 4, x + 20, y + 24], fill=dot)
        x += 30
    d.text((x, y), label, font=fb, fill=WHITE, stroke_width=3, stroke_fill=(0, 0, 0))
    if sub:
        d.text((x, y + 34), sub, font=gfx.font('Galmuri11.ttf', 24), fill=YEL, stroke_width=3, stroke_fill=(0, 0, 0))


def safe_overlay(img):
    """Tint the areas the Shorts UI covers (QC only)."""
    a = np.array(img).copy()
    m = np.zeros(a.shape[:2], bool)
    sx = a.shape[1] / 1080
    m[:int(SAFE['y0'] * sx)] = True
    m[int(SAFE['y1'] * sx):] = True
    m[:, :int(SAFE['x0'] * sx)] = True
    m[:, int(SAFE['x1'] * sx):] = True
    a[m] = (a[m] * 0.35 + np.array([200, 40, 40]) * 0.65).astype(np.uint8)
    return Image.fromarray(a)


def write_srt(cues, path):
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, 'w', encoding='utf-8') as f:
        for i, c in enumerate(cues, 1):
            f.write(f"{i}\n{ts(c.start)} --> {ts(c.end)}\n{c.plain}\n\n")


def write_script(cues, path, title, notes=""):
    """Narration script (same sentences as the captions) for TTS or a human voice."""
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f"{title} — 내레이션 대본\n녹음하거나 유튜브 앱 AI 음성/캡컷 TTS에 넣으세요. 자막과 같은 문장이라 소리를 꺼도 이해돼요.\n\n")
        for c in cues:
            f.write(f"[{c.start:05.1f} - {c.end:05.1f}]  {c.plain}\n")
        f.write("\n목소리를 얹으면 배경음악을 6~8dB 낮추세요.\n" + notes)
