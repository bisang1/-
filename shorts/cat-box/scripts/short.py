#!/usr/bin/env python3
"""고양이가 상자를 좋아하는 이유 (25초)
python scripts/short.py preview | all cat_box.mp4"""
import math
import sys
from multiprocessing import get_context
import numpy as np
from PIL import Image, ImageDraw
from kit import gfx, captions as cap, post, audio, pipeline
from kit.gfx import W, H, ball, rect, rrect, poly, line, glow, dot, text, tw, cam, seg, ease, back
from kit.captions import Cue, WHITE, YEL, RED, GRN, CYAN

DUR, FPS = 25.0, gfx.FPS
NF = int(DUR * FPS)
T_REWIND = 23.5
COLD_SRC = 20.2
CUES = [
    Cue(0.0, 2.0, [[("상자도 없는데", WHITE)], [("왜 들어가 앉지?!", RED)]], sfx=None),
    Cue(2.0, 2.6, [[("◀◀ 3분 전", YEL)]], sfx=None),
    Cue(2.6, 4.4, [[("비싼 캣타워를", WHITE)], [("사줬는데", YEL)]]),
    Cue(4.4, 6.4, [[("고른 건", WHITE)], [("택배 상자?!", RED)]]),
    Cue(6.4, 8.4, [[("이유 하나", WHITE)], [("숨으면 안심돼서", YEL)]]),
    Cue(8.4, 10.6, [[("보호소 고양이도", WHITE)], [("상자가 있으면", YEL)]]),
    Cue(10.6, 12.8, [[("스트레스가", WHITE)], [("더 빨리 줄었어요", GRN)]]),
    Cue(12.8, 14.8, [[("이유 둘", WHITE)], [("따뜻해서", YEL)]]),
    Cue(14.8, 17.0, [[("고양이가 편한 온도는", WHITE)], [("약 30도부터!", RED)]]),
    Cue(17.0, 19.2, [[("심지어 바닥에", WHITE)], [("네모만 붙여도", CYAN)]]),
    Cue(19.2, 21.5, [[("쏙 들어가", WHITE)], [("앉기도 해요!", GRN)]]),
    Cue(21.5, T_REWIND, [[("네모만 보면", WHITE)], [("못 참는 고양이", YEL)]]),
]
INK = (52, 32, 44)
ORANGE = ([(255, 214, 140), (250, 164, 74), (224, 118, 48), (164, 74, 40)], (190, 84, 36), (110, 48, 30))
GREY = ([(226, 232, 246), (164, 174, 204), (118, 126, 164), (76, 80, 116)], (84, 90, 130), (50, 50, 80))
BLACK = ([(120, 112, 150), (76, 68, 104), (50, 44, 74), (32, 28, 50)], (40, 34, 60), (20, 16, 34))
CREAM = ([(255, 255, 250), (252, 236, 212), (230, 202, 172), (180, 146, 126)], (216, 170, 126), (120, 90, 80))
CARD = [(244, 200, 144), (218, 164, 104), (184, 126, 76), (140, 90, 56)]
COL = (104, 62, 42)
ROOM = None


def jump(t, t0, t1, p, q, h):
    u = seg(t, t0, t1)
    return p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u - 4 * h * u * (1 - u)


def head(a, x, y, s, fur, eyes='open', look=0., t=0.):
    """x, y = centre of the head"""
    ramp, stripe, ol = fur
    for k in (-1, 1):
        tip = (x + k * 35 * s, y - 50 * s + (1.5 * s if math.sin(t * 5 + k) > .93 else 0))
        poly(a, [(x + k * 39 * s, y - 6 * s), tip, (x + k * 8 * s, y - 27 * s)], ramp, ol=ol)
        poly(a, [(x + k * 33 * s, y - 17 * s), (x + k * 32 * s, y - 40 * s), (x + k * 17 * s, y - 25 * s)], [(255, 190, 190), (240, 140, 150)])
    ball(a, x, y, 0, ramp, ol=ol, rx=43 * s, ry=33 * s)
    for k in (-1, 0, 1):
        line(a, (x + k * 9 * s, y - 29 * s), (x + k * 7 * s, y - (17 if k else 13) * s), stripe, max(2, int(4 * s)))
    for k in (-1, 1):
        for j in (0, 1):
            line(a, (x + k * 40 * s, y + (2 + j * 8) * s), (x + k * 31 * s, y + (3 + j * 6) * s), stripe, max(1, int(3 * s)))
        ball(a, x + k * 8 * s, y + 13 * s, 0, [(255, 255, 250), (250, 234, 220)], rx=11 * s, ry=8 * s)
        glow(a, x + k * 27 * s, y + 12 * s, 9 * s, (255, 140, 140), .9)
        ex, ey = x + k * 18 * s, y - 1 * s
        if eyes == 'open' and (t * .45) % 1 < .04:
            eyes_k = 'shut'
        else:
            eyes_k = eyes
        if eyes_k == 'shut':
            for q in range(-6, 7):
                rect(a, ex + q * s, ey + (3 - q * q / 9) * s, ex + q * s + 1, ey + (3 - q * q / 9) * s + 1, INK)
        else:
            r = 10 if eyes_k == 'wide' else 9
            ball(a, ex, ey, 0, [(230, 255, 150), (150, 220, 90)], ol=INK, rx=r * s, ry=(r + 1) * s)
            ball(a, ex + look * 3 * s, ey, 0, [INK, INK], rx=(7 if eyes_k == 'wide' else 4.5) * s, ry=8 * s)
            ball(a, ex + look * 3 * s - 2 * s, ey - 4 * s, max(1.2, 2.4 * s), [(255, 255, 255)] * 2)
        for j in (-1, 1):
            line(a, (x + k * 20 * s, y + (13 + j * 2) * s), (x + k * 52 * s, y + (12 + j * 6) * s), (255, 255, 255))
    poly(a, [(x - 4 * s, y + 7 * s), (x + 4 * s, y + 7 * s), (x, y + 12 * s)], [(255, 130, 140), (220, 80, 100)])
    for k in (-1, 1):
        line(a, (x, y + 13 * s), (x + k * 5 * s, y + 17 * s), INK, 1)


def cat(a, x, y, s=1., fur=ORANGE, eyes='open', look=0., t=0., sq=0.):
    """Sitting cat, y = floor line. sq squashes on landing."""
    ramp, stripe, ol = fur
    hy = y - (97 - 16 * sq) * s
    for i in range(16):
        u = i / 15
        ball(a, x + (30 + 34 * math.sin(u * 2.3)) * s, y - (6 + 48 * u) * s + math.sin(t * 3 + u * 3) * 3 * u, max(3, 7 * s), ramp[1:] if i % 5 else [stripe] * 2)
    ball(a, x, y - 38 * s, 0, ramp, ol=ol, rx=(37 + 7 * sq) * s, ry=(41 - 7 * sq) * s)
    ball(a, x, y - 42 * s, 0, [(255, 255, 250), (250, 232, 214)], rx=17 * s, ry=24 * s)
    for k in (-1, 1):
        for j in range(3):
            line(a, (x + k * 34 * s, y - (54 - j * 13) * s), (x + k * 23 * s, y - (51 - j * 13) * s), stripe, max(2, int(4 * s)))
        ball(a, x + k * 14 * s, y - 6 * s, 0, [(255, 255, 250), (244, 220, 200)], ol=ol, rx=13 * s, ry=8 * s)
    head(a, x, hy, s, fur, eyes, look, t)


def paws(a, x, y, s, fur, gap=24):
    for k in (-1, 1):
        ball(a, x + k * gap * s, y, 0, [(255, 255, 250), (244, 220, 200)], ol=fur[2], rx=11 * s, ry=8 * s)


def box_back(a, x, y, w, h):
    """x = centre, y = bottom"""
    poly(a, [(x - w, y - h), (x - w + 14, y - h - 18), (x + w - 14, y - h - 18), (x + w, y - h)], [(120, 76, 50), (90, 54, 40)], ol=COL)


def box_front(a, x, y, w, h, label=True):
    rrect(a, x - w, y - h, x + w, y, 2, CARD, ol=COL)
    for k in (-1, 1):
        poly(a, [(x + k * w, y - h), (x + k * (w + 20), y - h + 14), (x + k * (w + 16), y - h + 22), (x + k * w, y - h + 9)], CARD, ol=COL)
    rect(a, x - 9, y - h + 1, x + 9, y - h + 22, (250, 226, 170))
    if label:
        rrect(a, x + w - 44, y - 34, x + w - 10, y - 10, 2, [(255, 255, 255), (232, 232, 240)], ol=(140, 110, 100))
        for i in range(9):
            rect(a, x + w - 40 + i * 3, y - 30, x + w - 40 + i * 3 + (i % 3 == 0), y - 21, INK)
        rect(a, x + w - 40, y - 17, x + w - 20, y - 16, (150, 150, 160))


def build_room():
    a = gfx.canvas()
    gfx.vgrad(a, [(126, 214, 206), (88, 180, 188)], 0, 318)
    for x in range(0, W, 36):
        rect(a, x, 0, x + 17, 317, (112, 204, 200))
    rect(a, 0, 308, W, 318, (244, 248, 240))
    gfx.vgrad(a, [(222, 160, 108), (184, 118, 80), (130, 80, 66)], 319, H)
    for i, y in enumerate(range(336, H, 26)):
        rect(a, 0, y, W, y, (150, 92, 66))
        for x in range((i * 53) % 90, W, 90):
            rect(a, x, y, x, y + 25, (150, 92, 66))
    rrect(a, 196, 104, 280, 184, 4, [(150, 214, 255), (220, 244, 255)], ol=(255, 255, 255))
    ball(a, 226, 150, 12, [(255, 255, 255)] * 2, ry=7)
    ball(a, 240, 146, 13, [(255, 255, 255)] * 2, ry=9)
    rect(a, 237, 104, 239, 184, (255, 255, 255))
    rect(a, 196, 143, 280, 145, (255, 255, 255))
    return a


def tower(a, x, y, k):
    y += 240 * (1 - min(1, k))
    for px, h in ((x - 24, 130), (x + 24, 210)):
        rrect(a, px - 8, y - h, px + 8, y, 2, [(250, 226, 180), (206, 168, 120)], ol=(120, 86, 66), t=lambda xx, yy: ((yy * 1.) % 7) / 7)
    for px, h, w in ((x, 0, 54), (x - 20, 130, 34), (x + 14, 210, 42)):
        rrect(a, px - w, y - h - 13, px + w, y - h, 6, [(255, 190, 216), (226, 110, 160)], ol=(120, 40, 84))
    line(a, (x - 44, y - 130), (x - 44, y - 104), (90, 60, 90))
    ball(a, x - 44, y - 98, 7, [(255, 240, 130), (240, 170, 50)], ol=(140, 80, 30))


def living(t):
    a = ROOM.copy()
    tower(a, 72, 384, back(seg(t, 2.5, 3.0)))
    if t < 4.4:
        glow(a, 72, 260, 90, (255, 255, 200), .35)
        for i in range(5):
            if int(t * 6 + i) % 3:
                dot(a, 30 + (i * 41) % 100, 150 + (i * 67) % 190, (255, 255, 210), 2)
    bx, by = 222, 386
    box_back(a, bx, by, 56, 62)
    x, y = 150, 390
    if t < 4.4:
        box_front(a, bx, by, 56, 62)
        cat(a, x, y, .82, look=-1 if t < 3.7 else 1, t=t)
    elif t < 4.95:
        x, y = jump(t, 4.4, 4.95, (150, 390), (bx, 386), 90)
        if t < 4.75:
            box_front(a, bx, by, 56, 62)
        cat(a, x, y, .82, eyes='wide', look=1, t=t)
        if t >= 4.75:
            box_front(a, bx, by, 56, 62)
    else:
        b = 12 * math.exp(-(t - 4.95) * 7) * math.cos((t - 4.95) * 22)
        cat(a, bx, 386 + b, .82, eyes='shut' if t > 5.5 else 'wide', t=t)
        box_front(a, bx, by, 56, 62)
        paws(a, bx, 325, .9, ORANGE)
        for i in range(3):
            u = ((t - 5) * .7 + i / 3) % 1
            hx, hy, r = bx - 36 + i * 36 + math.sin(u * 6) * 4, 236 - u * 50, 5
            for k in (-1, 1):
                ball(a, hx + k * 3, hy, 4, [(255, 120, 150)] * 2)
            poly(a, [(hx - 7, hy + 1), (hx + 7, hy + 1), (hx, hy + 9)], [(255, 120, 150)] * 2)
    return a


def hide(t):
    a = gfx.canvas()
    gfx.vgrad(a, [(94, 74, 170), (70, 54, 140), (46, 36, 100)])
    yy, xx = gfx.grid(H, W)
    ang = np.arctan2(yy - 300, xx - 156) + t * .25
    a[(np.sin(ang * 12) > .2) & (gfx.bayer(H, W) < .6)] = (112, 88, 196)
    gfx.vgrad(a, [(80, 60, 130), (40, 30, 80)], 392, H)
    u = ease(seg(t, 6.4, 7.0))
    glow(a, 156, 290, 150, (255, 220, 130), .5 * u)
    box_back(a, 156, 392, 92, 92)
    head(a, 156, 330 - 64 * u, 1.35, ORANGE, 'wide' if t < 7.6 else 'shut', math.sin(t * 3) if t < 7.6 else 0, t)
    box_front(a, 156, 392, 92, 92)
    paws(a, 156, 301, 1.4, ORANGE, 34)
    for i in range(6):                         # loud noises bounce off the box
        q = (t * .9 + i / 6) % 1
        k = 1 if i % 2 else -1
        d = 175 - 120 * min(q / .55, 1) + max(0, q - .55) * 150
        x, y = 156 + k * d, 175 + (i // 2) * 66 - max(0, q - .55) * 90
        c = (255, 90, 90) if q < .55 else (150, 130, 190)
        poly(a, [(x - 9, y - 13), (x + 5, y - 13), (x, y - 3), (x + 9, y - 3), (x - 6, y + 14), (x - 2, y + 2), (x - 10, y + 2)], [c, c], ol=INK)
    return a


def shelter(t):
    a = gfx.canvas()
    gfx.vgrad(a, [(255, 224, 150), (250, 186, 110)])
    for i, (x, fur) in enumerate(((84, GREY), (228, CREAM))):
        k = back(seg(t, 8.4 + i * .15, 8.8 + i * .15))
        y0 = 104 + int(60 * (1 - min(1, k)))
        rrect(a, x - 66, y0, x + 66, 388, 8, [(108, 150, 214), (66, 98, 170)] if i == 0 else [(150, 130, 180), (96, 80, 136)], ol=(60, 44, 80))
        rect(a, x - 62, 356, x + 62, 384, (226, 214, 200))
        for bx in range(x - 52, x + 60, 26):
            rect(a, bx, y0 + 64, bx + 1, 355, (190, 210, 240) if i == 0 else (190, 180, 214))
        f = ease(seg(t, 10.7, 12.0))
        v = .95 - (.72 if i == 0 else .2) * f
        text(a, "스트레스", x - 54, y0 + 10, (255, 255, 255), 'b')
        rrect(a, x - 54, y0 + 28, x + 54, y0 + 44, 5, [(30, 26, 50), (20, 18, 36)], ol=(20, 14, 30))
        ramp = [(150, 250, 160), (60, 190, 100)] if v < .4 else [(255, 226, 110), (236, 160, 50)] if v < .7 else [(255, 140, 120), (224, 60, 70)]
        rrect(a, x - 52, y0 + 30, x - 52 + int(104 * v), y0 + 42, 4, ramp)
        shiver = math.sin(t * 45) * (1.6 if v > .5 else 0)
        calm = i == 0 and f > .6
        if i == 0:
            box_back(a, x, 380, 46, 50)
            head(a, x + shiver, 302, .9, fur, 'shut' if calm else 'open', 0, t)
            box_front(a, x, 380, 46, 50, False)
            paws(a, x, 331, .9, fur, 22)
        else:
            cat(a, x - 4 + shiver, 380, .8, fur, 'wide', math.sin(t * 4), t)
            for j in range(2):
                q = (t * 1.3 + j / 2) % 1
                ball(a, x + 34 + j * 12, 262 + q * 26, 4, [(200, 240, 255), (90, 170, 240)], ry=6)
        if calm:
            q = min(1.1, back(seg(t, 11.4, 11.7)))
            cx, cy = x + 40, 226
            poly(a, [(cx + u * q, cy + w * q) for u, w in ((-20, 0), (-7, 14), (24, -18), (17, -25), (-7, 0), (-13, -7))], [(190, 255, 170), (50, 200, 100)], ol=(16, 80, 50))
    return a


def warm(t):
    a = gfx.canvas()
    gfx.vgrad(a, [(90, 160, 236), (120, 196, 246), (70, 120, 200)])
    for i in range(34):
        x = (i * 71 + math.sin(t * 1.5 + i) * 10 + t * 12) % W
        dot(a, x, (i * 97 + t * 60) % 640, (236, 248, 255), 1 + i % 2)
    g = ease(seg(t, 12.9, 14.4))
    x, y = 126, 388
    glow(a, x, 320, 170, (255, 190, 90), .75 * g)
    rrect(a, x - 98, y - 150, x + 98, y, 4, CARD, ol=COL)             # cut-away cardboard shell
    for q in range(-94, 95, 8):
        line(a, (x + q, y - 146), (x + q + 4, y - 139), (150, 98, 60))
    rrect(a, x - 86, y - 137, x + 86, y - 10, 3, [(255, 196, 110), (246, 140, 76)] if g > .5 else [(150, 110, 100), (110, 76, 80)], ol=COL)
    br = math.sin(t * 2.4) * 2
    ball(a, x + 14, y - 46 - br / 2, 0, ORANGE[0], ol=ORANGE[2], rx=66, ry=37 + br)
    for i in range(4):
        line(a, (x + 26 + i * 12, y - 80 + i * 3), (x + 28 + i * 11, y - 64 + i * 3), ORANGE[1], 4)
    for i in range(22):
        u = i / 21
        ball(a, x + 72 - 96 * u, y - 24 + 9 * math.sin(u * 3.1), 8, ORANGE[0][1:] if i % 5 else [ORANGE[1]] * 2)
    head(a, x - 34, y - 58 - br, .95, ORANGE, 'shut', 0, t)
    for i in range(4):
        u = (t * .6 + i / 4) % 1
        for j in range(12):
            if g > .3:
                dot(a, x - 54 + i * 36 + math.sin(j * .5 + t * 4) * 4, y - 156 - u * 30 - j * 2, (255, 150, 90))
    temp = 22 + 9 * ease(seg(t, 14.6, 16.0))                           # thermometer
    tx = 258
    rrect(a, tx - 13, 142, tx + 13, 350, 12, [(255, 255, 255), (214, 224, 244)], ol=(60, 60, 100))
    ball(a, tx, 352, 22, [(255, 170, 150), (236, 60, 70), (170, 30, 60)], ol=(60, 60, 100), spec=(255, 255, 255))
    ly = 326 - (temp - 15) * 8.6
    rect(a, tx - 6, ly, tx + 6, 345, (236, 60, 70))
    for k in (20, 25, 30, 35):
        rect(a, tx - 12, 326 - (k - 15) * 8.6, tx - 7, 327 - (k - 15) * 8.6, INK)
    s = f"{int(temp)}도"
    rrect(a, tx - 30, 104, tx + 28, 134, 6, [(60, 44, 80), (40, 30, 60)], ol=(20, 14, 30))
    text(a, s, tx - 1 - tw(s, 'b', 2) / 2, 107, (255, 120, 100) if temp >= 30 else (150, 210, 255), 'b', None, 2)
    return a


def tape(t):
    a = ROOM.copy()
    P = [(48, 384), (90, 326), (222, 326), (264, 384)]
    u = seg(t, 17.2, 18.6) * 4
    if t > 19.6:
        poly(a, P, [(255, 240, 170), (250, 214, 130)])
        glow(a, 156, 300, 150, (255, 250, 190), .45)
    for i in range(4):
        q = min(1, max(0, u - i))
        if q > 0:
            p0, p1 = P[i], P[(i + 1) % 4]
            e = (p0[0] + (p1[0] - p0[0]) * q, p0[1] + (p1[1] - p0[1]) * q)
            line(a, p0, e, (30, 60, 130), 10)
            line(a, p0, e, (80, 170, 255), 7)
            if q < 1:
                ball(a, e[0], e[1] - 6, 13, [(150, 210, 255), (60, 140, 240)], ol=(30, 60, 130))
                ball(a, e[0], e[1] - 6, 5, [(250, 226, 180)] * 2, ol=(30, 60, 130))
    if t < 19.2:
        x = -50 + 82 * ease(seg(t, 17.6, 18.3))
        head(a, x, 250, 1.1, ORANGE, 'wide', 1, t)
    elif t < 19.7:
        x, y = jump(t, 19.2, 19.7, (30, 340), (156, 372), 90)
        cat(a, x, y, 1.3, eyes='wide', t=t)
    else:
        sq = math.exp(-(t - 19.7) * 6) * abs(math.cos((t - 19.7) * 14))
        cat(a, 156, 372, 1.45, eyes='wide' if t < 20.9 else 'shut', look=math.sin(t * 2.5), t=t, sq=sq)
        for i in range(6):
            if int(t * 5 + i) % 3:
                dot(a, 36 + (i * 47) % 240, 130 + (i * 83) % 150, (255, 255, 200), 2)
    return a


def grid4(t):
    a = gfx.canvas()
    gfx.vgrad(a, [(255, 150, 160), (240, 100, 140), (190, 60, 120)])
    yy, xx = gfx.grid(H, W)
    a[((xx + yy + t * 26) % 40 < 5) & (gfx.bayer(H, W) < .5)] = (255, 180, 180)
    for i, (fur, c) in enumerate(((ORANGE, CARD), (GREY, [(255, 236, 130), (240, 180, 60)]), (BLACK, [(150, 230, 255), (70, 160, 236)]), (CREAM, [(170, 240, 170), (70, 180, 120)]))):
        x, y = 88 + (i % 2) * 136, 238 + (i // 2) * 144
        k = back(seg(t, 21.55 + i * .16, 21.85 + i * .16))
        rrect(a, x - 62, y - 134, x + 62, y + 2, 6, [(90, 40, 90), (60, 26, 70)], ol=(255, 255, 255))
        if k > .05:
            b = abs(math.sin(t * 6.3 + i * 1.57)) * 6
            head(a, x, y - 58 + 40 * (1 - min(k, 1.1)) - b, .98, fur, 'open' if i % 2 else 'wide', math.sin(t * 3 + i), t + i)
        rrect(a, x - 58, y - 34, x + 58, y - 2, 3, c, ol=INK)
        if k > .5:
            paws(a, x, y - 34, .95, fur, 26)
    return a


def lo_frame(t):
    if t < 2.0:
        return cam(tape(COLD_SRC + t * .5), 1.1 - .05 * t, W / 2, H / 2)
    if t < 2.5:
        return post.glitch_rows(tape(COLD_SRC - (t - 2) * 5), int(t * 100), n=6, maxshift=16)
    if t < 6.4:
        z = living(t)
        return cam(z, 1 + 2.2 * ease(seg(t, 6.0, 6.4)), 212, 310) if t > 6.0 else z
    if t < 8.4:
        return hide(t)
    if t < 12.8:
        return shelter(t)
    if t < 17.0:
        return warm(t)
    if t < 21.5:
        return tape(t)
    return grid4(t)


SHAKE = [(0, 4), (4.95, 4), (19.7, 6)]
FLASH = [(6.4, .35), (19.7, .4)]
WIPE = [8.4, 12.8, 17.0, 21.5]


def frame_t(t):
    lo = post.wipe(post.flash(post.shake(lo_frame(t), t, SHAKE), t, FLASH), t, WIPE)
    im = Image.fromarray(post.finish(cap.punch(post.grade(lo), t, CUES)))
    d = ImageDraw.Draw(im)
    d.fontmode = '1'
    c = cap.current(CUES, t)
    if c:
        cap.draw(d, c.lines, t - c.start)
    return np.asarray(im)


def frame(f):
    t = f / FPS
    if t >= T_REWIND:
        u = (t - T_REWIND) / (DUR - 1 / FPS - T_REWIND)
        return post.glitch_rows(frame_t(min(T_REWIND - 1 / FPS, T_REWIND * (1 - min(1., u)) ** 1.6)), f, n=7)
    return frame_t(t)


def meow(mx, t, d=.42, f=620, g=.09):
    """Synthesised 'meow': a voice-like tone whose pitch rises then falls."""
    n = int(d * audio.SR)
    u = np.arange(n) / n
    ph = 2 * np.pi * np.cumsum(f * (1 + .45 * np.sin(np.pi * u ** .7))) / audio.SR
    s = sum(np.sin(ph * k) * w for k, w in ((1, 1), (2, .6), (3, .35), (4, .15)))
    mx.put(t, s * np.sin(np.pi * u) ** .6, g)


def make_audio(path):
    mx = audio.Mixer(DUR)
    mx.impact(0, .6)
    mx.crash(0, .15)
    meow(mx, .25)
    mx.drone(0, 2.0, .12)
    mx.tape_stop(2.0)
    mode = lambda t: 'light' if t < 6.4 else 'tension' if 17.0 <= t < 19.2 else 'full'
    mx.groove(2.5, T_REWIND, bpm=120, prog='minor_pop', mode=mode, lead_from=19.7)
    for c in CUES:
        if c.sfx == 'pop':
            mx.pop(c.start)
    mx.chime(2.9, [76, 81, 88], .05)
    mx.whoosh(4.4, .5, .15)
    mx.impact(4.95, .45)
    meow(mx, 5.4, f=700)
    for t in [6.3] + WIPE:
        mx.whoosh(t - .1, .3, .14)
    for k in range(5):
        mx.tick(6.8 + k * .3, .1)
    mx.chime(11.4, [76, 83], .06)
    for k in range(9):
        mx.blip(14.7 + k * .14, 700 + k * 90)
    for k in range(4):
        mx.whoosh(17.2 + k * .35, .3, .07)
    mx.riser(18.3, 1.4)
    mx.impact(19.7, .8)
    mx.crash(19.7, .2)
    meow(mx, 20.2)
    for k in range(4):
        mx.pop(21.6 + k * .16, 420 + 80 * k)
    mx.render(path, rewind_from=T_REWIND)


def parallel(pool, batch=48):
    """Ordered frame source for pipeline.render, computed on all cores in bounded batches."""
    buf = {}

    def get(f):
        if f not in buf:
            buf.clear()
            r = range(f, min(NF, f + batch))
            buf.update(zip(r, pool.map(frame, r, chunksize=4)))
        return buf[f]
    return get


def main():
    global ROOM
    ROOM = build_room()
    print("wide captions:", cap.check_widths(CUES))
    if len(sys.argv) > 1 and sys.argv[1] == 'preview':
        print(pipeline.preview(frame, [0, 1.3, 3.5, 4.65, 5.8, 7.2, 8.2, 9.6, 12.2, 13.8, 16.4, 18.1, 19.45, 20.4, 21.2, 22.9, 23.4, 24.2]))
        return
    out = sys.argv[2] if len(sys.argv) > 2 else 'short.mp4'
    make_audio('short_audio.wav')
    cap.write_srt(CUES, out.replace('.mp4', '.srt'))
    cap.write_script(CUES, out.replace('.mp4', '_narration.txt'), "고양이가 상자를 좋아하는 이유")
    with get_context('fork').Pool(4) as pool:
        pipeline.render(parallel(pool), NF, out, 'short_audio.wav', crf=20, grain=2)
    print('duration', pipeline.duration(out), 'LUFS', pipeline.loudness(out))
    pipeline.contact_sheet(out, out.replace('.mp4', '_sheet.png'), fps=1)


if __name__ == '__main__':
    main()
