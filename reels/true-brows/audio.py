"""Música original procedural + efectos de sonido + mezcla con la voz en off.
Salidas: mix_music.wav (voz+música+sfx) y mix_nomusic.wav (voz+sfx, para poner audio en tendencia en IG)."""
import numpy as np, subprocess, json, sys
from scipy.signal import butter, sosfilt, lfilter
import pyloudnorm as pyln

SR = 44100
DUR = 43.0
N = int(SR * DUR)
rng = np.random.default_rng(7)
t_all = np.arange(N) / SR

def env_exp(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))

def place(buf, sig, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= len(buf): return
    sig = sig[: len(buf) - i]
    if sig.ndim == 1:
        l = np.cos((pan + 1) * np.pi / 4); r = np.sin((pan + 1) * np.pi / 4)
        sig = np.stack([sig * l * 1.414, sig * r * 1.414], 1)
    buf[i:i + len(sig)] += sig * gain

def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], 'band', fs=SR, output='sos'), x)
def lp(x, f, order=2):
    return sosfilt(butter(order, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, order=2):
    return sosfilt(butter(order, f, 'high', fs=SR, output='sos'), x)

def sweep_filter(x, f0, f1, kind='low', block=256, curve=None):
    """time-varying 2-pole filter (block-wise)."""
    out = np.zeros_like(x); zi = None
    nb = (len(x) + block - 1) // block
    for b in range(nb):
        p = b / max(1, nb - 1)
        if curve is not None: p = curve(p)
        f = f0 * (f1 / f0) ** p
        f = min(max(f, 30), SR / 2 - 200)
        if kind == 'band':
            sos = butter(1, [f * 0.6, min(f * 1.6, SR / 2 - 100)], 'band', fs=SR, output='sos')
        else:
            sos = butter(2, f, kind, fs=SR, output='sos')
        if zi is None or zi.shape[0] != sos.shape[0]:
            from scipy.signal import sosfilt_zi
            zi = sosfilt_zi(sos) * 0
        seg = x[b * block:(b + 1) * block]
        y, zi = sosfilt(sos, seg, zi=zi)
        out[b * block:(b + 1) * block] = y
    return out

# ---------------- music ----------------
BAR = 2.16                     # 111.1 BPM, drop at 36.72 = bar 17
BEAT = BAR / 4
GROOVE_END = 41.04             # last downbeat (VO ends) -> final hit
BREAK = (35.64, 36.72)         # breakdown + riser before CTA drop

def midi(n): return 440 * 2 ** ((n - 69) / 12)

CHORDS = [  # (bass midi, pad notes)
    (33, [57, 60, 64, 67, 71]),   # Am9
    (29, [53, 57, 60, 64]),       # Fmaj7
    (36, [60, 64, 67, 74]),       # Cadd9
    (31, [55, 59, 62, 64]),       # G6
]

def kick():
    n = int(.42 * SR); tt = np.arange(n) / SR
    f = 46 + 95 * np.exp(-tt / .035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-tt / .16)
    click = hp(rng.standard_normal(n), 2500) * np.exp(-tt / .004) * .25
    return np.tanh((s + click) * 1.6) * .9

def clap():
    n = int(.28 * SR); tt = np.arange(n) / SR
    e = np.zeros(n)
    for d in (0, .011, .022):
        e += np.where(tt >= d, np.exp(-(tt - d) / .007), 0) * .55
    e += np.exp(-tt / .07) * .5
    return bp(rng.standard_normal(n), 900, 2600) * e * .9

def hat(open_=False):
    n = int((.16 if open_ else .05) * SR); tt = np.arange(n) / SR
    return hp(rng.standard_normal(n), 7500, 3) * np.exp(-tt / (.05 if open_ else .012)) * .5

def saw(freq, n, detune=0.0):
    tt = np.arange(n) / SR
    out = np.zeros(n)
    for d in (-detune, 0, detune):
        ph = (tt * freq * (1 + d)) % 1.0
        out += 2 * ph - 1
    return out / 3

def pad_chord(notes, n):
    s = sum(saw(midi(m), n, .004) for m in notes) / len(notes)
    s = lp(s, 1400, 2)
    a = np.minimum(1, np.arange(n) / (.35 * SR)); r = np.minimum(1, (n - np.arange(n)) / (.3 * SR))
    return s * a * r

def bass_note(freq, n):
    tt = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * tt) + .35 * np.sin(4 * np.pi * freq * tt) + .12 * saw(freq, n)
    e = np.minimum(1, np.arange(n) / (.004 * SR)) * np.exp(-tt / .28)
    return np.tanh(s * 1.4) * e

def pluck(freq, n):
    tt = np.arange(n) / SR
    s = saw(freq, n, .002)
    s = sweep_filter(s, 4200, 500, 'low', curve=lambda p: min(1, p * 3))
    return s * np.exp(-tt / .14)

drums = np.zeros((N, 2)); bass = np.zeros((N, 2)); pad = np.zeros((N, 2)); arp = np.zeros((N, 2))
K, C = kick(), clap()
nbars = int(np.ceil(DUR / BAR))
for b in range(nbars):
    t0 = b * BAR
    bass_m, notes = CHORDS[b % 4]
    in_break = lambda t: BREAK[0] <= t < BREAK[1]
    # pad (continues through break, filtered later)
    if t0 < GROOVE_END:
        place(pad, pad_chord(notes, int(BAR * SR)), t0, .55)
    for q in range(4):
        tb = t0 + q * BEAT
        if tb >= GROOVE_END or in_break(tb): continue
        place(drums, K, tb, 1.0)
        if q in (1, 3) and b > 0: place(drums, C, tb, .42, .05)
        place(drums, hat(), tb + BEAT / 2, .33, .25)
        if b >= 1: place(drums, hat(), tb + BEAT * .75, .12, -.3)
        # offbeat bass
        place(bass, bass_note(midi(bass_m + 12), int(BEAT * .45 * SR)), tb + BEAT / 2, .55)
        if q == 0: place(bass, bass_note(midi(bass_m + 12), int(BEAT * .3 * SR)), tb, .3)
    # arp plucks (16ths pattern subset) from bar 1
    if b >= 1 and t0 < GROOVE_END:
        pat = [0, 2, 3, 5, 6, 8, 10, 11, 13, 14]
        for i, s16 in enumerate(pat):
            tb = t0 + s16 * BEAT / 4
            if tb >= GROOVE_END or in_break(tb): continue
            m = notes[(i * 2) % len(notes)] + 12
            place(arp, pluck(midi(m), int(.3 * SR)), tb, .16, (-.35 if i % 2 else .35))

# sidechain pump on pad/bass/arp from kicks
pump = np.ones(N)
kn = int(.25 * SR); kcurve = 1 - .55 * np.exp(-np.arange(kn) / (.06 * SR))
for b in range(nbars):
    for q in range(4):
        tb = b * BAR + q * BEAT
        if tb >= GROOVE_END or (BREAK[0] <= tb < BREAK[1]): continue
        i = int(tb * SR); j = min(N, i + kn)
        pump[i:j] = np.minimum(pump[i:j], kcurve[:j - i])
pump = lfilter([.02], [1, -.98], pump)  # smooth
# breakdown: lowpass sweep on pad + arp
def break_filter(x):
    i0, i1 = int(BREAK[0] * SR), int(BREAK[1] * SR)
    seg = x[i0:i1].copy()
    for ch in range(2):
        seg[:, ch] = sweep_filter(seg[:, ch], 6000, 350, 'low', curve=lambda p: p ** .6)
    x[i0:i1] = seg
    return x
pad = break_filter(pad); arp = break_filter(arp)
music = drums * .9 + (bass * 1.0 + pad * .5 + arp) * pump[:, None]

# final chord ring at the end + fade
ring_n = int((DUR - GROOVE_END) * SR)
place(music, pad_chord(CHORDS[0][1] + [69], ring_n) * np.exp(-np.arange(ring_n) / (.9 * SR)), GROOVE_END, .9)
place(music, bass_note(midi(33 + 12), int(1.2 * SR)), GROOVE_END, .7)
place(music, K, GROOVE_END, 1.0)
fade = np.ones(N); fi = int((DUR - .6) * SR); fade[fi:] = np.linspace(1, 0, N - fi)
music *= fade[:, None]
music = np.stack([lp(music[:, 0], 16000), lp(music[:, 1], 16000)], 1)

# ---------------- SFX ----------------
sfx = np.zeros((N, 2))
def whoosh(dur=.5, up=True):
    n = int(dur * SR); x = rng.standard_normal(n)
    y = sweep_filter(x, 300 if up else 5000, 5000 if up else 300, 'band', curve=lambda p: p)
    tt = np.linspace(0, 1, n); e = np.sin(np.pi * tt ** .8) ** 2
    s = y * e
    pan = np.linspace(-.7, .7, n)
    return np.stack([s * np.cos((pan + 1) * np.pi / 4), s * np.sin((pan + 1) * np.pi / 4)], 1) * 1.6

def pop(f0=900, f1=320, dur=.09):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-tt / .015)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .03)

def tick():
    n = int(.05 * SR); tt = np.arange(n) / SR
    return (np.sin(2 * np.pi * 2200 * tt) * .6 + np.sin(2 * np.pi * 3300 * tt) * .3) * np.exp(-tt / .01)

def impact(dur=1.2):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = 38 + 70 * np.exp(-tt / .06)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .35)
    noise = lp(rng.standard_normal(n), 1800) * np.exp(-tt / .08) * .5
    return np.tanh((boom + noise) * 1.3)

def riser(dur=1.0):
    n = int(dur * SR); tt = np.linspace(0, 1, n)
    y = sweep_filter(rng.standard_normal(n), 400, 9000, 'band', curve=lambda p: p ** 1.5)
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * tt ** 2) / SR) * .25
    return (y * 1.3 + tone) * tt ** 2

def click():
    n = int(.012 * SR); tt = np.arange(n) / SR
    return hp(rng.standard_normal(n), 3000) * np.exp(-tt / .002)

def shimmer():
    n = int(.9 * SR); tt = np.arange(n) / SR
    s = sum(np.sin(2 * np.pi * f * tt + i) * np.exp(-tt / (.35 - i * .05)) for i, f in enumerate([1568, 2093, 2637, 3136]))
    return s * .25 * np.minimum(1, tt / .01)

WHOOSH = [3.17, 6.62, 8.72, 10.62, 13.22, 18.0, 24.7, 27.12, 30.24, 31.44, 38.35]
for i, tw in enumerate(WHOOSH):
    place(sfx, whoosh(.42, i % 2 == 0), tw - .2, .55)
POPS = [(7.3, 1), (11.34, 1), (11.98, .8), (13.62, .8), (14.3, .8), (15.95, .8), (17.3, .8),
        (23.26, 1.2), (26.74, 1), (28.52, .9), (29.78, .8), (30.74, 1), (33.34, .9), (37.36, .8), (39.78, .9)]
for tp, g in POPS:
    place(sfx, pop(), tp, .32 * g)
for tp in (19.8, 20.68, 21.56, 22.06):
    place(sfx, tick(), tp + .12, .3); place(sfx, pop(1200, 500, .07), tp, .22)
place(sfx, tick(), 35.48, .35); place(sfx, pop(700, 1100, .1), 35.4, .3)
place(sfx, whoosh(.22, True), 29.95, .35)   # strike
place(sfx, impact(), 0.0, .75)
place(sfx, impact(), 36.72, .7)
place(sfx, impact(.9), GROOVE_END, .45)
place(sfx, riser(BREAK[1] - BREAK[0]), BREAK[0], .32)
for k in range(6):
    place(sfx, click(), 39.26 + k * .055, .35, .1)
place(sfx, pop(500, 900, .12), 39.7, .3)
place(sfx, shimmer(), 40.5, .3, .2)

# ---------------- voice ----------------
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', sys.argv[1], '-af',
    'highpass=f=80,equalizer=f=220:t=q:w=1:g=-1.5,equalizer=f=3800:t=q:w=1.2:g=2.5,'
    'acompressor=threshold=-20dB:ratio=3:attack=6:release=120:makeup=2',
    '-ar', str(SR), '-ac', '2', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
vo = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
voice = np.zeros((N, 2)); voice[:min(N, len(vo))] = vo[:N]

meter = pyln.Meter(SR)
def norm_to(x, lufs):
    l = meter.integrated_loudness(x); return x * 10 ** ((lufs - l) / 20)
voice = norm_to(voice, -16.0)
# ducking envelope from voice
venv = np.abs(voice).mean(1)
venv = lfilter([1 - .9995], [1, -.9995], venv)
duck = 1 - .5 * np.clip(venv / (venv.max() * .25), 0, 1)
duck = lfilter([.0008], [1, -.9992], duck)  # slow release
music = norm_to(music, -26.0) * duck[:, None]
music[:int(.05 * SR)] *= np.linspace(0, 1, int(.05 * SR))[:, None]
sfx = norm_to(sfx, -27.0)

def finish(x, path):
    x = norm_to(x, -14.0)
    pk = np.abs(x).max()
    if pk > .89: x = np.tanh(x / .89 * 1.0) * .89 if pk > 1.2 else x * (.89 / pk)
    x = np.clip(x, -1, 1)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-',
                    '-c:a', 'pcm_s16le', path], input=x.astype(np.float32).tobytes(), check=True)
    print(path, 'LUFS', round(meter.integrated_loudness(x), 1), 'peak', round(20 * np.log10(np.abs(x).max()), 1))

finish(voice + music + sfx, 'mix_music.wav')
finish(voice + sfx * .8, 'mix_nomusic.wav')
finish(music + sfx, 'music_only.wav')
