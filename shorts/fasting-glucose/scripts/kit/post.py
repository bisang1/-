"""Low-res effects (shake, flash, stripe wipe, glitch) and the hi-res finishing pass (grade, upscale, vignette)."""
import math
import numpy as np
from . import gfx


def grade(lo, lift=1.22, sat=1.28, contrast=1.06):
    """Brighter, more saturated, slightly contrasty: dark murky frames lose in the feed."""
    x = lo.astype(np.float32) / 255
    x = 1 - (1 - x) ** lift
    l = x @ np.array([0.3, 0.59, 0.11], np.float32)
    x = l[..., None] + (x - l[..., None]) * sat
    x = (x - 0.5) * contrast + 0.5
    return (np.clip(x, 0, 1) * 255).astype(np.uint8)


def shake(lo, t, events):
    """events: list of (time, amplitude_px)."""
    for t0, amp in events:
        dt = t - t0
        if 0 <= dt < 0.35:
            o = amp * math.exp(-dt * 11)
            lo = gfx.cam(lo, 1, lo.shape[1] / 2 - o * math.sin(dt * 95), lo.shape[0] / 2 - o * math.cos(dt * 70), bg=lo)
    return lo


def flash(lo, t, events, color=(250, 250, 240)):
    """events: list of (time, strength 0..1). Dithered white flash."""
    for t0, a in events:
        dt = t - t0
        if 0 <= dt < 0.25:
            lo = lo.copy()
            m = gfx.bayer(*lo.shape[:2]) < a * math.exp(-dt * 14)
            lo[m] = color
    return lo


def wipe(lo, t, times, c1=(52, 146, 138), c2=(228, 162, 54)):
    """Diagonal two-colour stripe wipe at scene changes."""
    yy, xx = gfx.grid(*lo.shape[:2])
    for t0 in times:
        dt = t - t0
        if 0 <= dt < 0.15:
            lo = lo.copy()
            w = 26 * (1 - dt / 0.15)
            ph = (xx + yy * 0.6 - dt * 700) % 28
            lo[ph < w * 0.5] = c1
            lo[(ph >= w * 0.5) & (ph < w)] = c2
    return lo


def glitch_rows(img, seed, n=6, maxshift=40, band=None):
    """VHS-ish row shifts (works at any resolution)."""
    rr = np.random.RandomState(seed)
    img = img.copy()
    h = img.shape[0]
    hmax = max(8, h // 60)
    for _ in range(n):
        y = rr.randint(0, h - hmax)
        hh = rr.randint(2, hmax)
        img[y:y + hh] = np.roll(img[y:y + hh], rr.randint(-maxshift, maxshift + 1), axis=1)
    return img


_VIG = {}


def finish(lo, vignette=0.16):
    """x3 nearest upscale + soft vignette. Returns uint8 (1920, 1080, 3)."""
    hi = np.repeat(np.repeat(lo, gfx.SC, 0), gfx.SC, 1)
    key = (hi.shape, vignette)
    if key not in _VIG:
        h, w = hi.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        _VIG[key] = np.clip(1.04 - vignette * d ** 2.2, 0.8, 1.0)[..., None].astype(np.float32)
    return (hi.astype(np.float32) * _VIG[key]).astype(np.uint8)
