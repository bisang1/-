"""Pixel-art drawing primitives. All functions draw into a numpy uint8 (H, W, 3) array of any size,
working on a local window so they stay fast. Shading is dithered with a 4x4 Bayer matrix so ramps look
hand-pixelled instead of smooth."""
import math
import os
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

W, H, SC = 360, 640, 3            # low-res canvas, upscaled x3 -> 1080x1920
OW, OH = W * SC, H * SC
FPS = 30
OUTLINE = (44, 34, 52)            # coloured outline (reads better than pure black)

B4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 + 1 / 32
FONT_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'fonts')


@lru_cache(maxsize=16)
def bayer(h, w):
    return np.tile(B4, (h // 4 + 1, w // 4 + 1))[:h, :w]


@lru_cache(maxsize=16)
def grid(h, w):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return yy, xx


def canvas(color=(0, 0, 0), w=W, h=H):
    a = np.zeros((h, w, 3), np.uint8)
    a[:] = color
    return a


def dq(t, ramp, bay):
    """Dither-quantise t (0..1, any shape) into a colour ramp (list of RGB, light..dark or any order)."""
    p = np.array(ramp, np.uint8)
    n = len(p) - 1
    v = np.clip(t, 0, 1) * n
    b = np.floor(v)
    return p[np.minimum(b.astype(int) + ((v - b) > bay), n)]


def shade(a, mask, ramp, t):
    """Fill mask with ramp, t = per-pixel 0..1 (array same shape as a[...,0] or scalar)."""
    h, w = a.shape[:2]
    t = np.broadcast_to(np.asarray(t, np.float32), (h, w))
    a[mask] = dq(t[mask], ramp, bayer(h, w)[mask])


def vgrad(a, ramp, y0=0, y1=None):
    h, w = a.shape[:2]
    y1 = h if y1 is None else y1
    yy, _ = grid(h, w)
    m = (yy >= y0) & (yy < y1)
    shade(a, m, ramp, (yy - y0) / max(1, y1 - y0))


def vnoise(h, w, cell, seed):
    rs = np.random.RandomState(seed)
    g = rs.rand(h // cell + 3, w // cell + 3).astype(np.float32)
    return ndimage.zoom(g, cell, order=3)[:h, :w]


def fbm(h, w, seed, cells=(96, 40, 16), wts=(0.55, 0.3, 0.15)):
    return sum(vnoise(h, w, c, seed + i) * wt for i, (c, wt) in enumerate(zip(cells, wts)))


# ---------------------------------------------------------------- local-window shapes
def _win(a, x0, y0, x1, y1):
    h, w = a.shape[:2]
    return max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))


def _shade_local(a, x0, y0, x1, y1, m, ramp, t):
    p = np.array(ramp, np.uint8)
    n = len(p) - 1
    tm = np.clip(t, 0, 1) * n
    b = np.floor(tm)
    idx = np.minimum(b.astype(int) + ((tm - b) > bayer(*a.shape[:2])[y0:y1, x0:x1]), n)
    a[y0:y1, x0:x1][m] = p[idx[m]]


def rect(a, x0, y0, x1, y1, c):
    """inclusive rectangle"""
    x0, y0, x1, y1 = _win(a, x0, y0, x1 + 1, y1 + 1)
    if x1 > x0 and y1 > y0:
        a[y0:y1, x0:x1] = c


def ball(a, cx, cy, r, ramp, ol=None, spec=None, rx=None, ry=None):
    """Shaded sphere / ellipse lit from the top-left. ramp is light -> dark."""
    rx, ry = rx or r, ry or r
    x0, y0, x1, y1 = _win(a, cx - rx - 2, cy - ry - 2, cx + rx + 3, cy + ry + 3)
    if x1 <= x0 or y1 <= y0 or rx < 0.6:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    m = d <= 1
    t = np.sqrt(((xx - (cx - 0.35 * rx)) / rx) ** 2 + ((yy - (cy - 0.4 * ry)) / ry) ** 2) / 1.45
    _shade_local(a, x0, y0, x1, y1, m, ramp, t)
    sub = a[y0:y1, x0:x1]
    if ol is not None:
        sub[m & (d > 1 - 1.3 / max(rx, ry))] = ol
    if spec is not None and rx > 2.5:
        sm = np.sqrt(((xx - (cx - 0.38 * rx)) / max(1, 0.24 * rx)) ** 2 + ((yy - (cy - 0.42 * ry)) / max(1, 0.17 * ry)) ** 2) <= 1
        sub[sm] = spec


def rrect(a, x0, y0, x1, y1, r, ramp, ol=None, t=None):
    """Rounded rectangle; t=None -> vertical gradient through the ramp."""
    X0, Y0, X1, Y1 = _win(a, x0, y0, x1 + 1, y1 + 1)
    if X1 <= X0 or Y1 <= Y0:
        return
    im = Image.new('L', (X1 - X0, Y1 - Y0), 0)
    ImageDraw.Draw(im).rounded_rectangle((x0 - X0, y0 - Y0, x1 - X0, y1 - Y0), int(r), fill=255)
    m = np.asarray(im) > 0
    yy, xx = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
    tt = (yy - y0) / max(1, y1 - y0) if t is None else t(xx, yy)
    _shade_local(a, X0, Y0, X1, Y1, m, ramp, tt)
    if ol is not None:
        a[Y0:Y1, X0:X1][m & ~ndimage.binary_erosion(m)] = ol


def poly(a, pts, ramp, tfun=None, ol=None):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0, x1, y1 = _win(a, min(xs) - 1, min(ys) - 1, max(xs) + 2, max(ys) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    im = Image.new('L', (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(im).polygon([(x - x0, y - y0) for x, y in pts], fill=255)
    m = np.asarray(im) > 0
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    t = tfun(xx, yy) if tfun else (yy - y0) / max(1, y1 - y0)
    _shade_local(a, x0, y0, x1, y1, m, ramp, t)
    if ol is not None:
        a[y0:y1, x0:x1][m & ~ndimage.binary_erosion(m)] = ol


def line(a, p0, p1, c, w=1):
    x0, y0, x1, y1 = _win(a, min(p0[0], p1[0]) - w, min(p0[1], p1[1]) - w, max(p0[0], p1[0]) + w + 1, max(p0[1], p1[1]) + w + 1)
    if x1 <= x0 or y1 <= y0:
        return
    im = Image.new('L', (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(im).line([(p0[0] - x0, p0[1] - y0), (p1[0] - x0, p1[1] - y0)], fill=255, width=w)
    a[y0:y1, x0:x1][np.asarray(im) > 0] = c


def glow(a, cx, cy, r, c, amt=0.5):
    """Dithered radial glow (stays pixel-crisp)."""
    x0, y0, x1, y1 = _win(a, cx - r, cy - r, cx + r + 1, cy + r + 1)
    if x1 <= x0 or y1 <= y0 or amt <= 0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    m = (d < 1) & (bayer(*a.shape[:2])[y0:y1, x0:x1] < (1 - d) * amt)
    a[y0:y1, x0:x1][m] = c


def dot(a, x, y, c, r=1):
    if r <= 1:
        rect(a, x - 1, y, x + 1, y, c)
        rect(a, x, y - 1, x, y + 1, c)
    else:
        ball(a, x, y, r, [c, c])


def sparkle(a, x, y, c=(255, 236, 150)):
    dot(a, int(x), int(y), c)


def voronoi_fill(a, mask, spacing, ramp, border, seed=0, nucleus=None):
    """Organic cell texture (skin, scales, cobbles, crowds of tokens...)."""
    from scipy.spatial import cKDTree
    h, w = a.shape[:2]
    rs = np.random.RandomState(seed)
    gy, gx = np.mgrid[-spacing:h + spacing:spacing, -spacing:w + spacing:spacing]
    pts = np.stack([gx.ravel() + rs.uniform(-spacing / 3, spacing / 3, gx.size), gy.ravel() + rs.uniform(-spacing / 3, spacing / 3, gy.size)], 1)
    ys, xs = np.nonzero(mask)
    d, _ = cKDTree(pts).query(np.stack([xs, ys], 1), k=2)
    d1, d2 = d[:, 0], d[:, 1]
    n = len(ramp) - 1
    tt = np.clip(d1 / (spacing * 0.7), 0, 1) * n
    b = np.floor(tt).astype(int)
    p = np.array(ramp, np.uint8)
    a[ys, xs] = p[np.minimum(b + ((tt - b) > bayer(h, w)[ys, xs]), n)]
    br = (d2 - d1) < 1.4
    a[ys[br], xs[br]] = border
    if nucleus is not None:
        nu = d1 < 1.6
        a[ys[nu], xs[nu]] = nucleus


def cam(src, s=1.0, cx=None, cy=None, rot=0.0, bg=None, out_w=W, out_h=H):
    """Camera: zoom s around source point (cx, cy) (+ rotation). Nearest sampling keeps pixels crisp."""
    cx = src.shape[1] / 2 if cx is None else cx
    cy = src.shape[0] / 2 if cy is None else cy
    yy, xx = grid(out_h, out_w)
    c, sn = math.cos(-rot), math.sin(-rot)
    dx, dy = (xx - out_w / 2) / s, (yy - out_h / 2) / s
    sx = np.floor(cx + c * dx - sn * dy + 0.5).astype(int)
    sy = np.floor(cy + sn * dx + c * dy + 0.5).astype(int)
    ok = (sx >= 0) & (sx < src.shape[1]) & (sy >= 0) & (sy < src.shape[0])
    out = np.zeros((out_h, out_w, 3), np.uint8) if bg is None else bg.copy()
    out[ok] = src[sy[ok], sx[ok]]
    return out


# ---------------------------------------------------------------- pixel fonts (Galmuri, SIL OFL)
FONTS = {'s': ('Galmuri9.ttf', 10), 'r': ('Galmuri11.ttf', 12), 'b': ('Galmuri11-Bold.ttf', 12)}


@lru_cache(maxsize=None)
def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


@lru_cache(maxsize=4096)
def _tmask(s, k):
    f = font(*FONTS[k])
    w = max(1, f.getbbox(s)[2] + 1)
    im = Image.new('L', (w, FONTS[k][1] + 3), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = '1'
    d.text((0, 0), s, font=f, fill=255)
    return np.asarray(im) > 0


def tw(s, k='r', sc=1):
    return _tmask(s, k).shape[1] * sc if s else 0


def text(a, s, x, y, c, k='r', n=None, sc=1):
    """Low-res pixel text (becomes part of the art and scales with the camera). n = typed chars."""
    if n is not None:
        s = s[:max(0, int(n))]
    if not s:
        return
    m = _tmask(s, k)
    if sc > 1:
        m = np.repeat(np.repeat(m, sc, 0), sc, 1)
    h, w = m.shape
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(a.shape[1], x + w), min(a.shape[0], y + h)
    if x1 > x0 and y1 > y0:
        a[y0:y1, x0:x1][m[y0 - y:y1 - y, x0 - x:x1 - x]] = c


# ---------------------------------------------------------------- easing
def clip(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def seg(t, a, b):
    return clip((t - a) / (b - a))


def ease(x):
    x = clip(x)
    return x * x * (3 - 2 * x)


def back(x, c=1.7):
    """overshoot pop-in 0->1"""
    x = clip(x)
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
