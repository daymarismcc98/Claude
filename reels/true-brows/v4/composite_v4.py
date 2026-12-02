"""Compositor: video base 720x1280 -> 1080x1920 con zooms/punches, flashes, color, nitidez,
congelado final con desenfoque + overlay de gráficos (PNG RGBA por cuadro) + audio."""
import subprocess, numpy as np, cv2, sys, os, math

SRC, OVDIR, AUDIO, OUT, TLF = sys.argv[1:6]
import json
TL = json.load(open(TLF))
FPS, W, H, DUR = 30, 1080, 1920, TL['dur']
NF = int(round(DUR * FPS))
SW, SH = 720, 1280
VO_END = TL['vid_end']

CUTS = TL['cuts']
SECTIONS = []
KEYS = []
SHOTS = [0.0] + CUTS + [DUR + 1]

def zoom_at(t):
    # solo un acercamiento lento y continuo por toma (sin golpes de zoom)
    k = max(i for i, c in enumerate(SHOTS) if c <= t)
    a, b = SHOTS[k], min(SHOTS[k + 1], VO_END + 2)
    p = min(1.0, (t - a) / max(.3, b - a))
    z = 1.0 + .035 * (p if k % 2 == 0 else 1 - p)
    if t > VO_END: z *= 1 + .02 * (t - VO_END)
    return z

def flash_at(t):
    return 0.0

def shake_at(t):
    return 0.0, 0.0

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
    buf = dec.stdout.read(fsz)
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
