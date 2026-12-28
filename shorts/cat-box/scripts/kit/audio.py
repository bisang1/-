"""Synthesised soundtrack: no samples, no licensing issues. A Mixer holds stereo buses; instruments and
SFX are scheduled in seconds so they land exactly on visual events. Loudness (-14 LUFS) is set at mux time."""
import math
import wave
import numpy as np
from scipy import signal

SR = 44100
PROGS = {   # (bass root, chord tones) per bar
    'minor_pop': [(45, [57, 60, 64, 69]), (41, [53, 57, 60, 65]), (48, [55, 60, 64, 67]), (43, [55, 59, 62, 67])],   # Am F C G
    'major_pop': [(48, [60, 64, 67, 72]), (43, [55, 59, 62, 67]), (45, [57, 60, 64, 69]), (41, [53, 57, 60, 65])],   # C G Am F
    'lofi': [(45, [57, 60, 64, 67]), (41, [53, 57, 60, 64]), (43, [55, 59, 62, 65]), (40, [52, 55, 59, 62])],
}
HOOK = [76, 74, 72, 74, 76, 79, 76, 72, 77, 76, 74, 72, 74, 72, 69, 67]


def mf(m):
    return 440 * 2 ** ((m - 69) / 12)


class Mixer:
    def __init__(self, dur, seed=5):
        self.N = int(SR * dur)
        self.dur = dur
        self.L = np.zeros(self.N)
        self.R = np.zeros(self.N)
        self.duck = np.zeros((2, self.N))     # music bus, side-chained to the kick
        self.rev = np.zeros(self.N)
        self.kicks = np.zeros(self.N)
        self.rnd = np.random.RandomState(seed)

    # ------------------------------------------------ utils
    def tv(self, d):
        return np.arange(int(d * SR)) / SR

    def env(self, n, a=0.003, k=8.0):
        tt = np.arange(n) / SR
        return np.minimum(1, tt / a) * np.exp(-tt * k)

    def adsr(self, n, a, r):
        e = np.ones(n)
        na, nr = max(1, min(n, int(a * SR))), max(1, min(n, int(r * SR)))
        e[:na] = np.linspace(0, 1, na)
        e[-nr:] *= np.linspace(1, 0, nr)
        return e

    def noise(self, d):
        return self.rnd.uniform(-1, 1, int(d * SR))

    @staticmethod
    def lp(x, f):
        return signal.sosfilt(signal.butter(2, f, 'low', fs=SR, output='sos'), x)

    @staticmethod
    def hp(x, f):
        return signal.sosfilt(signal.butter(2, f, 'high', fs=SR, output='sos'), x)

    @staticmethod
    def bp(x, a, b):
        return signal.sosfilt(signal.butter(2, [a, b], 'band', fs=SR, output='sos'), x)

    def put(self, t0, s, g=1.0, pan=0.0, rv=0.15, duck=False):
        i = int(t0 * SR)
        if i >= self.N or i < 0 or g == 0:
            return
        j = min(self.N, i + len(s))
        a = (pan + 1) * math.pi / 4
        x = s[:j - i] * g
        if duck:
            self.duck[0, i:j] += x * math.cos(a)
            self.duck[1, i:j] += x * math.sin(a)
        else:
            self.L[i:j] += x * math.cos(a)
            self.R[i:j] += x * math.sin(a)
        self.rev[i:j] += x * rv

    # ------------------------------------------------ drums
    def kick(self, t, g=0.55):
        n = int(0.3 * SR)
        f = 44 + 120 * np.exp(-np.arange(n) / SR * 30)
        self.put(t, np.sin(2 * np.pi * np.cumsum(f) / SR) * self.env(n, 0.001, 9), g, 0, 0)
        i = int(t * SR)
        if 0 <= i < self.N:
            self.kicks[i] = 1

    def snare(self, t, g=0.2):
        n = int(0.2 * SR)
        s = self.bp(self.noise(0.2), 1000, 7000) * self.env(n, 0.001, 20) + np.sin(2 * np.pi * 190 * self.tv(0.2)) * self.env(n, 0.001, 30) * 0.5
        self.put(t, s, g, 0.05, 0.3)

    def clap(self, t, g=0.15):
        for o in (0, 0.012, 0.024):
            n = int(0.15 * SR)
            self.put(t + o, self.bp(self.noise(0.15), 1200, 5000) * self.env(n, 0.0005, 25), g, 0.1, 0.3)

    def hat(self, t, g=0.05, pan=0.3, open_=False):
        d = 0.22 if open_ else 0.045
        n = int(d * SR)
        self.put(t, self.hp(self.noise(d), 7500) * self.env(n, 0.0005, 10 if open_ else 75), g, pan, 0.03)

    def crash(self, t, g=0.16):
        n = int(1.8 * SR)
        s = self.hp(self.noise(1.8), 4000) * self.env(n, 0.001, 2.4)
        self.put(t, s, g, -0.3, 0.4)
        self.put(t, np.roll(s, 400), g, 0.3, 0)

    def impact(self, t, g=0.6):
        self.kick(t, g)
        n = int(1.1 * SR)
        self.put(t, self.lp(self.noise(1.1), 1400) * self.env(n, 0.001, 4), g * 0.45, 0, 0.5)

    # ------------------------------------------------ sfx
    def pop(self, t, f0=380, f1=1150, d=0.07, g=0.1, pan=0.0):
        n = int(d * SR)
        self.put(t, np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, n)) / SR) * self.env(n, 0.002, 28), g, pan, 0.2)

    def whoosh(self, t, d, g=0.12, up=True):
        n = int(d * SR)
        x = np.linspace(0, 1, n)
        e = x ** 2.5 if up else np.sin(np.pi * x)
        self.put(t, self.bp(self.noise(d), 500, 5000) * e, g, -0.3, 0.2)
        self.put(t, self.bp(self.noise(d), 500, 5000) * e, g, 0.3, 0)

    def chime(self, t, notes, g=0.06, step=0.05):
        for k, m in enumerate(notes):
            n = int(0.9 * SR)
            tt = self.tv(0.9)
            s = (np.sin(2 * np.pi * mf(m) * tt) + 0.25 * np.sin(2 * np.pi * mf(m) * 3 * tt)) * self.env(n, 0.002, 5)
            self.put(t + k * step, s, g, -0.4 + 0.2 * k, 0.5)

    def tick(self, t, g=0.16):
        n = int(0.014 * SR)
        self.put(t, self.hp(self.noise(0.014), 2500) * self.env(n, 0.0005, 200), g, self.rnd.uniform(-0.2, 0.2), 0.03)

    def typing(self, t, chars, dur, g=0.16):
        for k in range(chars):
            self.tick(t + k * dur / max(1, chars) + self.rnd.uniform(0, 0.02), g)

    def blip(self, t, f=1800, d=0.02, g=0.04, pan=0.0):
        n = int(d * SR)
        self.put(t, np.sign(np.sin(2 * np.pi * f * self.tv(d))) * self.env(n, 0.001, 40), g, pan, 0.2)

    def alarm(self, t, d, g=0.07):
        n = int(d * SR)
        tt = self.tv(d)
        f = np.where((tt * 4) % 1 < 0.5, 988, 740)
        s = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5
        self.put(t, self.lp(s, 3000) * self.adsr(n, 0.01, 0.05), g, 0, 0.2)

    def heartbeat(self, t, d, bpm=100, g=0.45):
        for k in range(int(d * bpm / 60) + 1):
            tb = t + k * 60 / bpm
            if tb < t + d:
                self.kick(tb, g * 0.7)
                self.kick(tb + 0.16, g * 0.45)

    def drone(self, t, d, g=0.18, root=33):
        n = int(d * SR)
        tt = self.tv(d)
        s = np.sin(2 * np.pi * mf(root) * tt) + 0.5 * np.sin(2 * np.pi * mf(root + 7.1) * tt)
        self.put(t, s * self.adsr(n, 0.05, 0.2), g, 0, 0.1)

    def tape_stop(self, t, d=0.5, g=0.12):
        """the '◀◀ 30초 전' rewind sound"""
        n = int(d * SR)
        f = np.geomspace(900, 60, n)
        self.put(t, np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.linspace(1, 0, n) * 0.5, g, 0, 0.1)
        self.put(t, self.hp(self.noise(d), 2000) * np.linspace(1, 0.2, n), g * 0.7, 0, 0.1)

    def riser(self, t, d, g=0.18):
        n = int(d * SR)
        x = np.linspace(0, 1, n)
        s = (self.lp(self.noise(d), 900) * (1 - x) + self.hp(self.noise(d), 2500) * x) * x ** 2
        self.put(t, s, g, 0, 0.3)

    # ------------------------------------------------ music
    def pad(self, t, notes, d, g=0.03, cutoff=1800):
        n = int(d * SR)
        Ls, Rs = np.zeros(n), np.zeros(n)
        for m in notes:
            for det, pn in ((-0.1, -0.7), (0, 0), (0.1, 0.7)):
                v = 2 * ((self.tv(d) * mf(m + det) + self.rnd.uniform()) % 1) - 1
                a = (pn + 1) * math.pi / 4
                Ls += v * math.cos(a)
                Rs += v * math.sin(a)
        e = self.adsr(n, 0.08, 0.3)
        i = int(t * SR)
        j = min(self.N, i + n)
        if j <= i:
            return
        self.duck[0, i:j] += (self.lp(Ls, cutoff) * e)[:j - i] * g
        self.duck[1, i:j] += (self.lp(Rs, cutoff) * e)[:j - i] * g
        self.rev[i:j] += (self.lp(Ls + Rs, cutoff) * e)[:j - i] * g * 0.2

    def pluck(self, t, m, g=0.07, pan=0.0):
        n = int(0.28 * SR)
        s = self.lp(np.where((self.tv(0.28) * mf(m)) % 1 < 0.25, 1.0, -1.0), 4200) * self.env(n, 0.002, 12)
        self.put(t, s, g, pan, 0.2, duck=True)

    def bass(self, t, m, d, g=0.2):
        n = int(d * SR)
        s = np.sin(2 * np.pi * mf(m) * self.tv(d)) * 0.6 + self.lp(np.where((self.tv(d) * mf(m + 12)) % 1 < 0.3, 1.0, -1.0), 1500) * 0.55
        self.put(t, s * self.adsr(n, 0.004, 0.03), g, 0, 0, duck=True)

    def lead(self, t, m, d, g=0.1):
        n = int(d * SR)
        tt = self.tv(d)
        ph = np.cumsum(mf(m) * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * tt))) / SR
        s = (2 * (ph % 1) - 1) * 0.5 + np.where(ph % 1 < 0.5, 1, -1) * 0.3
        self.put(t, self.lp(s, 5000) * self.adsr(n, 0.01, 0.05), g, 0.1, 0.35, duck=True)

    def groove(self, t0, t1, bpm=120, prog='minor_pop', mode=lambda t: 'full', lead_from=None):
        """Music bed. mode(t) -> 'full' | 'light' | 'tension' | 'off' per beat, so sections can breathe."""
        B = 60 / bpm
        chords = PROGS[prog]
        nb = int((t1 - t0) / (4 * B)) + 1
        for bar in range(nb):
            tb = t0 + bar * 4 * B
            root, tones = chords[bar % 4]
            m0 = mode(tb)
            if m0 != 'off':
                self.pad(tb, [x - (12 if m0 == 'tension' else 0) for x in tones], 4 * B + 0.3, 0.032,
                         900 if m0 == 'tension' else (1600 if m0 == 'light' else 2600))
            for b in range(4):
                t = tb + b * B
                if t >= t1:
                    break
                m = mode(t)
                if m == 'off':
                    continue
                if m == 'tension':
                    if b % 2 == 0:
                        self.kick(t, 0.4)
                        self.kick(t + 0.18, 0.25)
                    self.hat(t + B / 2, 0.03, 0.5)
                    continue
                light = m == 'light'
                self.kick(t, 0.42 if light else 0.55)
                if b % 2:
                    self.snare(t, 0.14 if light else 0.2)
                    if not light:
                        self.clap(t, 0.14)
                for e in range(2 if light else 4):
                    self.hat(t + e * B / (2 if light else 4), 0.05 if e % 2 else 0.03, 0.3 if e % 2 else -0.2)
                if not light:
                    self.hat(t + B / 2, 0.035, 0.4, True)
                for e in range(2):
                    self.bass(t + e * B / 2, root - 12 + (12 if e else 0), B / 2 * 0.9, 0.16 if light else 0.2)
                for e in range(4):
                    self.pluck(t + e * B / 4, tones[(b * 4 + e) % 4] + 12, 0.07, -0.5 if e % 2 else 0.5)
                if lead_from is not None and t >= lead_from:
                    k = int((t - lead_from) / B * 2)
                    for e in range(2):
                        self.lead(t + e * B / 2, HOOK[(k + e) % 16], B / 2 * 0.9, 0.1)

    # ------------------------------------------------ render
    def render(self, path, rewind_from=None, rewind_power=1.6):
        a = math.exp(-1 / (SR * 0.1))
        duck = 1 - 0.5 * np.minimum(1, signal.lfilter([1.0], [1.0, -a], self.kicks))
        L = self.L + self.duck[0] * duck
        R = self.R + self.duck[1] * duck
        irn = int(2.0 * SR)
        tt = np.arange(irn) / SR
        for buf in (L, R):
            ir = self.lp(self.rnd.normal(0, 1, irn) * np.exp(-tt * 3.0), 6000)
            ir /= np.sqrt((ir ** 2).sum())
            buf += signal.fftconvolve(self.hp(self.rev, 220), ir)[:self.N] * 0.6
        mix = np.stack([L, R])
        if rewind_from is not None:   # reversed, sped-up audio for the loop rewind
            i0 = int(rewind_from * SR)
            m_ = self.N - i0
            idx = (rewind_from * SR * (1 - np.linspace(0, 1, m_)) ** rewind_power).astype(int).clip(0, i0 - 1)
            mix[:, i0:] = mix[:, idx] * 0.6
        mix = np.tanh(mix * 1.2)
        mix /= max(1e-9, np.abs(mix).max()) / 0.95
        with wave.open(path, 'wb') as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((mix.T * 32767).astype(np.int16).tobytes())
