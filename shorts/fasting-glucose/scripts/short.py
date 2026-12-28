#!/usr/bin/env python3
"""공복혈당 쇼츠 (30초): 굶었는데 왜 혈당이 높을까?
python scripts/short.py preview | all fasting_glucose.mp4"""
import math
import sys
import numpy as np
from PIL import Image, ImageDraw
from kit import gfx, captions as cap, post, audio, pipeline
from kit.gfx import W, H, ball, rect, rrect, poly, line, glow, dot, text, tw, cam, seg, ease, back
from kit.captions import Cue, WHITE, YEL, RED, GRN, CYAN

DUR, FPS = 30.0, gfx.FPS
NF = int(DUR * FPS)
T_REWIND = 28.5
COLD_SRC = 18.4

CUES = [
    Cue(0.0, 2.0, [[("굶었는데", WHITE)], [("혈당이 올랐다?!", RED)]], sfx=None),
    Cue(2.0, 2.6, [[("◀◀ 8시간 전", YEL)]], sfx=None),
    Cue(2.6, 4.6, [[("밤 11시부터", WHITE)], [("아무것도 안 먹었는데", YEL)]]),
    Cue(4.6, 6.6, [[("아침 공복혈당이", WHITE)], [("108?!", RED)]]),
    Cue(6.6, 8.8, [[("당을 내보낸 건", WHITE)], [("바로 내 간", YEL)]]),
    Cue(8.8, 11.0, [[("자는 동안에도", WHITE)], [("뇌는 당이 필요해서", CYAN)]]),
    Cue(11.0, 13.2, [[("간이 당을 조금씩", WHITE)], [("흘려보내요", YEL)]]),
    Cue(13.2, 15.4, [[("원래는 인슐린이", CYAN)], [("적당히 잠그는데", WHITE)]]),
    Cue(15.4, 17.6, [[("간이 그 신호를", WHITE)], [("잘 못 들으면?", RED)]]),
    Cue(17.6, 20.0, [[("그래서 굶어도", WHITE)], [("혈당이 높은 것!", GRN)]]),
    Cue(20.0, 22.0, [[("100~125면", WHITE)], [("당뇨병 전단계", YEL)]]),
    Cue(22.0, 24.2, [[("126 이상이면", WHITE)], [("당뇨병 의심", RED)]]),
    Cue(24.2, 26.4, [[("한 번으론 몰라요", WHITE)], [("꼭 다시 검사!", GRN)]]),
    Cue(26.4, T_REWIND, [[("공복혈당은", WHITE)], [("밤사이 간의 성적표", YEL)]]),
]

SUGAR = [(255, 250, 200), (255, 220, 90), (240, 170, 40), (180, 110, 20)]
RBC = [(255, 150, 130), (232, 70, 70), (180, 34, 50), (120, 20, 40)]
LIVER = [(240, 150, 110), (206, 96, 76), (164, 62, 60), (112, 38, 50)]
INS = [(210, 250, 255), (110, 210, 245), (50, 140, 210), (30, 80, 150)]
STEEL = [(235, 240, 250), (170, 180, 205), (110, 118, 150), (70, 74, 104)]
INK = (44, 24, 40)
VY0, VY1 = 306, 392                     # blood vessel
PX = 226                                # tap x
RS = np.random.RandomState(7)
PART = [(RS.uniform(0, W + 40), RS.uniform(VY0 + 16, VY1 - 16), RS.uniform(0, 6.28), RS.uniform(.85, 1.2)) for _ in range(46)]
CELLS = [(i * 58, RS.uniform(VY0 + 22, VY1 - 22), RS.uniform(0, 6.28)) for i in range(7)]
BG = None


def lerp(t, pts):
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if t < b:
            return va + (vb - va) * ease(seg(t, a, b))
    return pts[-1][1]


def flow(t):
    return lerp(t, [(6.6, .12), (10.8, .12), (11.3, .4), (13.7, .4), (14.6, .06), (15.6, .06), (16.4, 1), (26.4, 1), (26.7, .1)])


def glucose(t):
    return lerp(t, [(6.6, 88), (11, 88), (13.2, 92), (15.6, 90), (17.8, 108), (26.4, 108), (27.2, 92)])


def count(t):
    return int(lerp(t, [(6.6, 5), (11, 6), (13.2, 12), (15.6, 8), (18.0, 46), (26.4, 46), (27.2, 9)]))


def build_bg():
    a = gfx.canvas()
    m = np.ones((H, W), bool)
    gfx.voronoi_fill(a, m, 26, [(44, 92, 122), (36, 74, 108), (28, 56, 92)], (24, 46, 80), seed=4, nucleus=(70, 130, 150))
    gfx.vgrad(a, [(255, 170, 150), (206, 84, 90)], VY0 - 10, VY0)
    gfx.vgrad(a, [(150, 24, 46), (196, 44, 60), (150, 24, 46)], VY0, VY1)
    gfx.vgrad(a, [(206, 84, 90), (130, 40, 66)], VY1, VY1 + 10)
    for x in range(8, W, 24):
        rect(a, x, VY0 - 6, x + 9, VY0 - 5, (255, 206, 190))
    return a


def sugar(a, x, y, r=6):
    pts = [(x + r * math.cos(k * math.pi / 3), y + r * math.sin(k * math.pi / 3)) for k in range(6)]
    poly(a, pts, SUGAR, lambda xx, yy: ((xx - x) + (yy - y)) / (3 * r) + .45, ol=(140, 80, 10))
    rect(a, int(x - r * .35), int(y - r * .5), int(x), int(y - r * .5), (255, 255, 255))


def meter(a, t, v):
    col = [(255, 140, 110), (220, 56, 60)] if v >= 100 else [(150, 250, 160), (60, 180, 100)]
    rrect(a, 26, 102, 286, 138, 8, [(38, 34, 60), (22, 20, 38)], ol=(10, 8, 20))
    text(a, "혈당", 34, 114, (240, 240, 250), 'b')
    x0, x1 = 66, 192
    rrect(a, x0, 113, x1, 127, 4, [(14, 12, 24), (30, 26, 48)])
    w = int((x1 - x0) * np.clip((v - 70) / 45, .05, 1))
    rrect(a, x0, 113, x0 + w, 127, 4, col)
    c = (255, 110, 96) if v >= 100 else (130, 245, 150)
    if v < 100 or int(t * 6) % 3:
        s = str(int(round(v)))
        text(a, s, 238 - tw(s, 'b', 2), 108, c, 'b', None, 2)
    text(a, "mg/dL", 242, 116, (210, 210, 230), 's')


def face(a, x, y, mood, t):
    if mood == 'sleep':
        for s in (-1, 1):
            line(a, (x + s * 20 - 6, y), (x + s * 20, y + 3), INK, 2)
            line(a, (x + s * 20, y + 3), (x + s * 20 + 6, y), INK, 2)
        ball(a, x, y + 15, 4, [(120, 30, 40), (90, 20, 34)])
    else:
        up = 3 if (t * .7) % 1 < .06 else 7
        for s in (-1, 1):
            ball(a, x + s * 20, y, 6, [INK, INK], ry=up)
            if up > 3:
                rect(a, x + s * 20 - 3, y - 4, x + s * 20 - 1, y - 2, (255, 255, 255))
        for i in range(-7, 8):
            rect(a, x + i, y + 13 - i * i // 14, x + i, y + 14 - i * i // 14, INK)
    for s in (-1, 1):
        glow(a, x + s * 33, y + 10, 9, (255, 150, 150), .8)


def liver(a, t, mood, deaf):
    b = math.sin(t * (9 if deaf else 2.4)) * 2
    ol = (84, 26, 40)
    pts = [(36, 196), (44, 172), (70, 158), (110, 154), (160, 160), (206, 168), (244, 180), (252, 192), (238, 206),
           (200, 222), (170, 238), (140, 256), (104, 270), (70, 268), (46, 246), (36, 220)]
    p = np.array(pts, float)                                   # rounded by Chaikin subdivision
    for _ in range(3):
        q = np.roll(p, -1, 0)
        p = np.stack([p * .75 + q * .25, p * .25 + q * .75], 1).reshape(-1, 2)
    p[:, 1] += b
    poly(a, [tuple(z) for z in p], LIVER, lambda xx, yy: ((xx - 40) * .35 + (yy - 150)) / 180, ol=ol)
    for i in range(16):
        ball(a, 62 + i * 3, 172 + b - i * .55, 2, [(255, 206, 170)] * 2)
    line(a, (178, 166 + b), (166, 200 + b), (140, 50, 54), 2)
    face(a, 108, 206 + b, mood, t)
    if deaf:
        for k in range(48):
            th = math.pi + math.pi * k / 47
            ball(a, 108 + 58 * math.cos(th), 196 + b + 50 * math.sin(th), 4, [(110, 80, 200), (60, 40, 130)])
        for s in (-1, 1):
            rrect(a, 108 + s * 58 - 10, 190 + b, 108 + s * 58 + 10, 224 + b, 7, [(190, 160, 255), (110, 80, 200), (60, 40, 130)], ol=(34, 20, 70))
        for i in range(3):
            u = (t * .9 + i / 3) % 1
            x, y = 34 + i * 60 + math.sin(u * 7) * 5, 176 - u * 30
            ball(a, x, y, 3, [(255, 240, 140)] * 2)
            line(a, (x + 3, y), (x + 3, y - 10), (255, 240, 140), 2)
    elif mood == 'sleep':
        for i in range(3):
            u = (t * .5 + i / 3) % 1
            text(a, "z", 160 + u * 24, 160 - u * 16, (200, 230, 255), 'b', None, 1 + (u > .5))


def tap(a, t, f):
    rrect(a, PX - 9, 196, PX + 9, 292, 3, STEEL, ol=(50, 52, 80), t=lambda xx, yy: (xx - PX + 9) / 18)
    rrect(a, PX - 14, 284, PX + 14, 298, 3, STEEL, ol=(50, 52, 80))
    th = f * 5
    cy = 252
    ball(a, PX, cy, 17, [(255, 130, 120), (220, 50, 60), (150, 24, 44)], ol=(90, 14, 30))
    ball(a, PX, cy, 11, STEEL)
    for k in range(2):
        dx, dy = 13 * math.cos(th + k * math.pi / 2), 13 * math.sin(th + k * math.pi / 2)
        line(a, (PX - dx, cy - dy), (PX + dx, cy + dy), (200, 40, 54), 4)
    n = int(2 + f * 20)
    for i in range(n):
        u = (t * (1.1 + f) + i / n) % 1
        sugar(a, PX + math.sin(i * 2.4) * (2 + 13 * f * u), 298 + u * 48, 5 + (f > .6))


def insulin(a, t):
    if not (13.2 <= t < 20 or t >= 26.4):
        return
    t_in = 13.2 if t < 20 else 26.4
    shout = 15.4 <= t < 20
    x = 330 - 62 * ease(seg(t, t_in, t_in + .4)) + (math.sin(t * 40) * 1.5 if shout else 0)
    y = 236 + math.sin(t * 5) * 2
    line(a, (x - 12, y + 6), (PX + 14, 250), (30, 80, 150), 4)
    ball(a, x, y, 19, INS, ol=(20, 50, 110), spec=(255, 255, 255))
    for s in (-1, 1):
        ball(a, x + s * 7, y - 1, 3, [INK, INK])
        if shout:
            line(a, (x + s * 11, y - 9), (x + s * 4, y - 6), INK, 2)
    if shout:
        ball(a, x, y + 9, 5, [(150, 30, 50), (110, 20, 40)])
        for i in range(3):                    # shout waves that never get through the headphones
            u = (t * 1.6 + i / 3) % 1
            r = 8 + 22 * u
            for k in range(-4, 5):
                dot(a, x - 18 - r * math.cos(k * .16), y - 16 + r * math.sin(k * .16) - u * 12, (190, 245, 255))
    else:
        line(a, (x - 4, y + 8), (x + 4, y + 8), INK, 2)
    text(a, "인슐린", x - tw("인슐린", 'b') / 2, y - 36, (190, 245, 255), 'b')


def body(t):
    a = BG.copy()
    f, v, n = flow(t), glucose(t), count(t)
    if v >= 100:
        glow(a, 150, 220, 170, (150, 60, 90), .55 + .2 * math.sin(t * 9))
    for x0, y, ph in CELLS:
        x = (x0 + t * 34) % (W + 50) - 25
        yy = y + math.sin(t * 2 + ph) * 4
        ball(a, x, yy, 15, RBC, ol=(96, 12, 34), ry=11)
        ball(a, x, yy, 7, [(150, 24, 44), (200, 50, 60)], ry=4)
    for i, (x0, y, ph, sp) in enumerate(PART[:n]):
        x = (x0 + t * 44 * sp) % (W + 40) - 20
        sugar(a, x, y + math.sin(t * 3 + ph) * 4, 6)
    tap(a, t, f)
    deaf = 15.4 <= t < 26.4
    liver(a, t, 'awake' if (deaf or t < 8.8 or 11 <= t < 13.2 or t >= 26.4) else 'sleep', deaf)
    insulin(a, t)
    if 8.8 <= t < 11:                         # the brain asks for fuel
        k = back(seg(t, 8.8, 9.2))
        bx, by = 242, 196
        r = 30 * max(.1, k)
        for s in (-1, 1):
            ball(a, bx + s * r * .45, by, r * .72, [(255, 214, 224), (246, 150, 180), (206, 96, 140)], ol=(120, 44, 84), ry=r * .8)
        for j in range(4):
            yy = by - 14 + j * 9
            for s in (-1, 1):
                line(a, (bx + s * 8, yy), (bx + s * 24, yy + 4 * (-1) ** j), (190, 80, 126), 2)
        for i in range(5):
            u = (t * .8 + i / 5) % 1
            sugar(a, 200 + 40 * u + math.sin(i * 3) * 8, 306 - 82 * u, 5)
    if t >= 26.9:
        k = back(seg(t, 26.9, 27.3))
        x, y = 196, 160 + 20 * (1 - k)
        for i in range(3):
            dot(a, 40 + i * 62, 158 + math.sin(t * 6 + i) * 6, (255, 240, 150), 3)
        poly(a, [(x - 20, y + 4), (x - 7, y + 17), (x + 22, y - 14), (x + 15, y - 20), (x - 7, y + 4), (x - 13, y - 3)],
             [(190, 255, 170), (70, 210, 110)], ol=(20, 90, 50))
    meter(a, t, v)
    return a


def bedroom(t):
    u = ease(seg(t, 3.0, 4.5))                # night -> morning
    a = gfx.canvas()
    mix = lambda c1, c2: tuple(int(p + (q - p) * u) for p, q in zip(c1, c2))
    gfx.vgrad(a, [mix((62, 66, 130), (255, 222, 180)), mix((44, 44, 104), (244, 184, 150))], 0, 380)
    for x in range(20, W, 40):
        rect(a, x, 0, x + 1, 379, mix((54, 56, 118), (246, 200, 164)))
    rrect(a, 34, 116, 164, 236, 5, [mix((16, 20, 62), (120, 196, 255)), mix((50, 50, 120), (255, 226, 170))], ol=(96, 64, 60))
    for i in range(9):
        if u < .6:
            dot(a, 44 + (i * 37) % 110, 126 + (i * 23) % 80, (230, 230, 255))
    ball(a, 126, 150 - 60 * u if u < .4 else 400, 15, [(255, 252, 220), (240, 226, 160)])
    if u > .4:
        ball(a, 76, 260 - 90 * u, 19, [(255, 250, 200), (255, 214, 100), (255, 170, 70)])
        rect(a, 34, 237, 164, 270, mix((44, 44, 104), (247, 196, 160)))
    rect(a, 98, 116, 100, 236, (120, 84, 74))
    rect(a, 34, 175, 164, 177, (120, 84, 74))
    rrect(a, 28, 234, 170, 242, 2, [(176, 126, 98), (120, 84, 74)])
    cx, cy = 236, 156                          # clock 11:00 -> 7:00
    ball(a, cx, cy, 34, [(255, 255, 255), (236, 236, 244), (190, 190, 210)], ol=(60, 50, 80))
    for k in range(12):
        dot(a, cx + 27 * math.sin(k * math.pi / 6), cy - 27 * math.cos(k * math.pi / 6), (120, 110, 140))
    hr = 11 + 8 * u
    for th, L, w in ((hr * math.pi / 6, 15, 4), (hr * 2 * math.pi, 23, 2)):
        line(a, (cx, cy), (cx + L * math.sin(th), cy - L * math.cos(th)), (60, 44, 80), w)
    gfx.vgrad(a, [mix((74, 54, 92), (190, 130, 96)), mix((40, 30, 62), (120, 76, 60))], 380, H)
    # bed + sleeper
    rrect(a, 18, 262, 34, 420, 5, [(196, 130, 90), (120, 74, 56)], ol=(70, 40, 40))
    rrect(a, 24, 338, 300, 400, 8, [(250, 246, 255), (190, 184, 214)], ol=(90, 80, 120))
    rrect(a, 36, 306, 118, 344, 14, [(255, 255, 255), (214, 214, 240)], ol=(110, 100, 150))
    br = math.sin(t * 3) * 2
    ball(a, 88, 304, 25, [(255, 226, 196), (246, 190, 150), (214, 146, 116)], ol=(110, 62, 60))
    ball(a, 78, 288, 25, [(96, 64, 60), (60, 38, 44)], ry=13)
    ball(a, 65, 300, 9, [(96, 64, 60), (60, 38, 44)], ry=15)
    if t < 4.5:
        for x in (88, 101):
            line(a, (x - 4, 305), (x + 3, 305), INK, 2)
        for i in range(3):
            q = (t * .6 + i / 3) % 1
            text(a, "Z", 116 + q * 40, 280 - q * 40, (220, 230, 255), 'b', None, 1 + (q > .4))
    else:
        for x in (87, 101):
            ball(a, x, 304, 5, [(255, 255, 255)] * 2, ol=INK)
            rect(a, x, 303, x + 1, 305, INK)
        ball(a, 95, 317, 4, [(120, 30, 40)] * 2)
        text(a, "!", 122, 262, (255, 90, 80), 'b', None, 2)
    rrect(a, 108, 316 - br, 306, 392, 18, [(130, 190, 255), (76, 124, 226), (50, 80, 170)], ol=(30, 44, 110))
    for i in range(6):
        dot(a, 136 + i * 29, 346 + (i % 2) * 22 - br, (220, 236, 255), 3)
    if t >= 4.6:                              # glucose meter pops up
        k = max(.02, back(seg(t, 4.6, 4.95)))
        y = 268 + 90 * (1 - min(1, k))
        glow(a, 214, y, 84, (255, 120, 100), .6)
        rrect(a, 160, y - 50, 268, y + 50, 14, [(255, 255, 255), (214, 222, 240), (160, 170, 204)], ol=(50, 50, 90))
        rrect(a, 170, y - 38, 258, y + 14, 5, [(36, 40, 64), (22, 24, 44)], ol=(20, 20, 40))
        s = "108" if t > 5.05 else str(RS2[int(t * 30) % 30])
        text(a, s, 215 - tw(s, 'b', 3) / 2, y - 32, (255, 120, 100), 'b', None, 3)
        text(a, "mg/dL", 226, y + 1, (200, 204, 230), 's')
        ball(a, 214, y + 31, 10, [(130, 220, 255), (50, 130, 220)], ol=(24, 60, 130))
    return a


RS2 = np.random.RandomState(1).randint(70, 140, 30)


def bands(t):
    a = gfx.canvas()
    gfx.vgrad(a, [(60, 96, 170), (40, 60, 130), (30, 40, 96)])
    yy, xx = gfx.grid(H, W)
    a[((xx + yy + t * 20) % 40 < 3) & (gfx.bayer(H, W) < .5)] = (84, 124, 200)
    text(a, "공복혈당 (mg/dL)", 156 - tw("공복혈당 (mg/dL)", 'b') / 2, 104, (255, 255, 255), 'b')
    hot = 1 if t < 22 else 2
    rows = [("126 이상", "당뇨병 의심", [(255, 150, 130), (226, 60, 70)], 2),
            ("100~125", "전단계", [(255, 236, 130), (240, 170, 50)], 1),
            ("100 미만", "정상", [(170, 250, 160), (60, 180, 110)], 0)]
    for i, (n, lab, ramp, k) in enumerate(rows):
        y = 128 + i * 86
        g = 6 if k == hot else 0
        p = math.sin(t * 9) * 2 if g else 0
        if g:
            rrect(a, 24 - p, y - 5 - p, 288 + p, y + 77 + p, 14, [(255, 255, 255)] * 2)
        rrect(a, 30, y, 282, y + 72, 10, ramp if g else [tuple(int(c * .55) for c in q) for q in ramp], ol=(24, 24, 50))
        text(a, n, 44, y + 12, INK if g else (30, 30, 50), 'b', None, 2)
        text(a, lab, 44, y + 40, INK if g else (30, 30, 50), 'b', None, 2)
        if g:
            by = y + 38 - abs(math.sin(t * 6)) * 10
            sugar(a, 242, by, 21)
            for s in (-1, 1):
                ball(a, 242 + s * 7, by - 2, 3, [INK, INK])
            ball(a, 242, by + 8, 3 if k == 1 else 5, [(130, 40, 30)] * 2)
    return a


def retest(t):
    a = gfx.canvas()
    gfx.vgrad(a, [(120, 220, 210), (60, 160, 180), (40, 100, 150)])
    yy, xx = gfx.grid(H, W)
    a[((xx - yy + t * 20) % 44 < 4) & (gfx.bayer(H, W) < .5)] = (150, 236, 220)
    for i, (x, t0, lab) in enumerate(((92, 24.2, "1차"), (222, 24.9, "2차"))):
        k = back(seg(t, t0, t0 + .35))
        if k <= .02:
            continue
        y = 250 + 140 * (1 - min(1, k)) + math.sin(t * 4 + i) * 3
        rrect(a, x - 54, y - 92, x + 54, y + 100, 10, [(255, 255, 255), (228, 232, 246)], ol=(40, 50, 90))
        rrect(a, x - 54, y - 92, x + 54, y - 58, 10, [(255, 130, 120), (220, 64, 76)], ol=(40, 50, 90))
        for s in (-1, 1):
            rrect(a, x + s * 30 - 3, y - 102, x + s * 30 + 3, y - 80, 3, STEEL, ol=(50, 52, 80))
        text(a, lab, x - tw(lab, 'b', 2) / 2, y - 88, (255, 255, 255), 'b', None, 2)
        poly(a, [(x, y - 48), (x + 26, y + 4), (x - 26, y + 4)], RBC)     # blood drop
        ball(a, x, y + 10, 28, RBC, spec=(255, 230, 220))
        if t > t0 + .5:
            q = min(1.2, back(seg(t, t0 + .5, t0 + .75)))
            cx, cy = x + 14, y + 62
            P = [(-26, 0), (-9, 18), (30, -22), (21, -31), (-9, 0), (-17, -9)]
            poly(a, [(cx + u * q, cy + v * q) for u, v in P], [(170, 255, 160), (50, 200, 100)], ol=(16, 80, 50))
    return a


def dissolve(p, q, u):
    m = gfx.bayer(H, W) < u
    p = p.copy()
    p[m] = q[m]
    return p


def lo_frame(t):
    if t < 2.0:
        return cam(body(COLD_SRC + t * .6), 1.12 - .06 * t, W / 2, H / 2)
    if t < 2.5:
        return post.glitch_rows(body(COLD_SRC - (t - 2.0) * 4), int(t * 100), n=6, maxshift=16)
    if t < 6.0:
        return bedroom(t)
    if t < 6.6:
        z = cam(bedroom(t), 6 ** ease(seg(t, 6.0, 6.5)), 160, 350)
        return dissolve(z, body(6.6), seg(t, 6.4, 6.6)) if t > 6.4 else z
    if t < 20.0:
        return cam(body(t), 1 + .04 * seg(t, 6.6, 17.6), W / 2, H / 2)
    if t < 24.2:
        return bands(t)
    if t < 26.4:
        return retest(t)
    return body(t)


SHAKE = [(0.0, 4), (5.05, 4), (15.6, 3), (17.6, 5), (22.0, 4)]
FLASH = [(6.6, .3), (17.6, .4)]
WIPE = [20.0, 24.2, 26.4]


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


def make_audio(path):
    mx = audio.Mixer(DUR)
    mx.impact(0, .7)
    mx.crash(0, .16)
    mx.heartbeat(.05, 1.95, 115)
    mx.drone(0, 2.0)
    mx.tape_stop(2.0)
    mode = lambda t: 'light' if t < 6.6 else 'tension' if 15.4 <= t < 17.6 else 'full'
    mx.groove(2.5, T_REWIND, bpm=120, prog='minor_pop', mode=mode, lead_from=17.6)
    for c in CUES:
        if c.sfx == 'pop':
            mx.pop(c.start)
    for k in range(12):
        mx.tick(3.0 + k * .125, .1)
    mx.alarm(5.05, .6, .05)
    mx.whoosh(5.9, .7, .2)
    for k in range(6):
        mx.chime(11.1 + k * .33, [76 + k % 3 * 3], .04)
    mx.chime(14.5, [72, 79], .05)
    mx.riser(16.2, 1.4)
    mx.impact(17.6, .8)
    mx.crash(17.6, .2)
    for t in WIPE:
        mx.whoosh(t - .1, .3, .14)
    mx.impact(22.0, .45)
    mx.chime(24.75, [79], .06)
    mx.chime(25.45, [84], .06)
    mx.chime(26.9, [72, 76, 79, 84, 88])
    mx.render(path, rewind_from=T_REWIND)


def main():
    global BG
    BG = build_bg()
    print("wide captions:", cap.check_widths(CUES))
    if len(sys.argv) > 1 and sys.argv[1] == 'preview':
        print(pipeline.preview(frame, [0, 1.2, 2.2, 3.1, 5.6, 7.6, 10, 12.2, 14.7, 16.5, 18.8, 21, 23, 25.6, 27.8, 29.2]))
        return
    out = sys.argv[2] if len(sys.argv) > 2 else 'short.mp4'
    make_audio('short_audio.wav')
    cap.write_srt(CUES, out.replace('.mp4', '.srt'))
    cap.write_script(CUES, out.replace('.mp4', '_narration.txt'), "굶었는데 왜 혈당이 높을까?")
    pipeline.render(frame, NF, out, 'short_audio.wav')
    print('duration', pipeline.duration(out), 'LUFS', pipeline.loudness(out))
    pipeline.contact_sheet(out, out.replace('.mp4', '_sheet.png'), fps=1)


if __name__ == '__main__':
    main()
