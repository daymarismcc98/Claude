"""Compositor: video base 720x1280 -> 1080x1920 con zooms/punches, flashes, color, nitidez,
congelado final con desenfoque + overlay de gráficos (PNG RGBA por cuadro) + audio."""
import subprocess, numpy as np, cv2, sys, os, math

SRC, OVDIR, AUDIO, OUT = sys.argv[1:5]
FPS, W, H, DUR = 30, 1080, 1920, 43.0
NF = int(round(DUR * FPS))
SW, SH = 720, 1280
VO_END = 41.4

CUTS = [1.733, 2.2, 3.267, 4.367, 6.1, 6.8, 7.967, 9.367, 9.9, 10.467, 11.4, 12.0, 13.333, 14.4, 15.8, 16.467,
        18.067, 18.633, 20.0, 20.567, 21.133, 21.567, 23.6, 24.133, 26.333, 27.467, 28.967, 30.3, 30.867,
        31.567, 33.0, 34.133, 35.333, 36.067, 37.067, 37.4, 38.433, 38.833, 39.733, 40.167]
SECTIONS = [3.267, 6.8, 13.333, 18.067, 27.467, 30.3, 36.72]          # flash + big punch
KEYS = [1.36, 1.52, 4.56, 7.52, 9.76, 11.52, 16.0, 17.36, 23.36, 26.8, 28.56, 30.96, 33.44, 34.4, 35.52, 38.48, 39.28]
SHOTS = [0.0] + CUTS + [DUR + 1]

def zoom_at(t):
    # slow drift per shot, alternating in / out
    k = max(i for i, c in enumerate(SHOTS) if c <= t)
    a, b = SHOTS[k], min(SHOTS[k + 1], VO_END + 2)
    p = min(1.0, (t - a) / max(.3, b - a))
    z = 1.0 + .06 * (p if k % 2 == 0 else 1 - p)
    # opening punch (hook)
    z *= 1 + .16 * math.exp(-t / .22)
    for c in CUTS:
        if t >= c: z *= 1 + (.13 if any(abs(c - s) < .05 for s in SECTIONS) else .045) * math.exp(-(t - c) / .16)
    for s in SECTIONS:
        if t >= s and not any(abs(c - s) < .05 for c in CUTS): z *= 1 + .12 * math.exp(-(t - s) / .18)
    for kt in KEYS:
        d = t - kt
        if d >= 0: z *= 1 + .05 * (1 - math.exp(-d / .035)) * math.exp(-d / .22)
    if t > VO_END: z *= 1 + .03 * (t - VO_END)
    return z

def flash_at(t):
    a = 0.0
    for s in SECTIONS:
        d = t - s
        if -1 / FPS < d < .25: a = max(a, .75 * math.exp(-max(d, 0) / .06))
    return a

def shake_at(t):
    dx = dy = 0.0
    for s in SECTIONS + [0.0]:
        d = t - s
        if 0 <= d < .3:
            amp = 10 * (1 - d / .3)
            dx += amp * math.sin(d * 90); dy += amp * math.cos(d * 70)
    return dx, dy

# color grade LUT (gentle S-curve, warm, slight lift)
x = np.arange(256) / 255.0
curve = x + .07 * np.sin(2 * np.pi * (x - .5)) * -1 * 0 + 0
curve = np.clip(.5 + (x - .5) * 1.07, 0, 1)
curve = curve ** .97
curve = .02 + .97 * curve
lut = np.stack([np.clip(curve * 1.025, 0, 1), curve, np.clip(curve * .965, 0, 1)], 1)
LUT = (lut * 255).astype(np.uint8).reshape(1, 256, 3)
yy, xx = np.mgrid[0:H, 0:W]
r = np.sqrt(((xx - W / 2) / (W * .62)) ** 2 + ((yy - H / 2) / (H * .62)) ** 2)
VIG = (1 - .28 * np.clip(r - .45, 0, 1) ** 1.6).astype(np.float32)[..., None]

dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', SRC, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                        '-i', '-', '-i', AUDIO, '-map', '0:v', '-map', '1:a',
                        '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-profile:v', 'high', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-b:a', '256k', '-ar', '44100', '-shortest', '-movflags', '+faststart', OUT],
                       stdin=subprocess.PIPE)
fsz = SW * SH * 3
last = None
for i in range(NF):
    t = i / FPS
    buf = dec.stdout.read(fsz) if t < VO_END - 1e-6 else b''
    if len(buf) == fsz:
        last = np.frombuffer(buf, np.uint8).reshape(SH, SW, 3)
    src = last
    z = zoom_at(t); s = (W / SW) * z
    dx, dy = shake_at(t)
    M = np.array([[s, 0, W / 2 - s * SW / 2 + dx], [0, s, H / 2 - s * SH / 2 + dy]], np.float32)
    fr = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    if t > VO_END:  # freeze-frame end card: progressive blur
        sig = 16 * min(1, (t - VO_END) / .45)
        if sig > .3: fr = cv2.GaussianBlur(fr, (0, 0), sig)
    else:
        bl = cv2.GaussianBlur(fr, (0, 0), 1.3)
        fr = cv2.addWeighted(fr, 1.45, bl, -.45, 0)
    fr = cv2.LUT(fr, LUT)
    f = fr.astype(np.float32)
    lum = f.mean(2, keepdims=True)
    f = lum + (f - lum) * 1.08
    f *= VIG
    a = flash_at(t)
    if a > 0: f = f * (1 - a) + 255 * a
    ov = cv2.imread(os.path.join(OVDIR, f'{i:05d}.png'), cv2.IMREAD_UNCHANGED)
    ov = cv2.cvtColor(ov, cv2.COLOR_BGRA2RGBA).astype(np.float32)
    al = ov[..., 3:4] / 255.0
    f = ov[..., :3] * al + f * (1 - al)
    enc.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    if i % 150 == 0: print(f'{i}/{NF}', flush=True)
enc.stdin.close(); enc.wait(); dec.kill()
print('done', OUT)
