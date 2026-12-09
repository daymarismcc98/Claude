"""Reel v5 (nuevo guion con voz en off + cierre a cámara). Dos versiones con gancho distinto:
  A  "Casos como estos llegan todos los días a mi estudio" sobre el microblading mal realizado.
  B  Ella a cámara: "Si ya te dedicas al mundo de la belleza, realizas cejas, pestañas o eres cosmetóloga..."
Uso: python3 build_v5.py <src.mov> <A|B> <outdir>
Genera base_cut.mp4 (720x1280 sin efectos), vo.wav (voz reensamblada) y timeline.json."""
import json, subprocess, sys, os
import numpy as np
import pyloudnorm as pyln

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, VER, OUT = sys.argv[1], sys.argv[2].upper(), sys.argv[3]
FPS, SR = 30, 44100
END_HOLD = .6           # cierre: último cuadro congelado (nítido) tras el final
CAM_FROM = 46.567       # desde aquí la fuente es ella a cámara (sonido directo)

SRC_CUTS = [0.5, 1.667, 3.4, 5.067, 5.767, 6.933, 8.333, 8.867, 9.433, 10.367, 10.967, 12.333, 13.367, 14.4, 15.8,
            16.467, 18.067, 18.633, 19.9, 20.533, 20.833, 21.4, 22.1, 24.1, 26.3, 27.8, 28.367, 29.833, 31.533,
            33.133, 33.7, 34.4, 35.833, 36.367, 37.5, 38.7, 39.433, 40.433, 40.867, 41.9, 42.267, 43.967, 44.767,
            45.733, 46.567]

# video: (cuadro inicial, cuadro final exclusivo, velocidad)
# audio: (inicio s, fin s, instante nuevo s | None = pegado al anterior + gap, roles, fade in, fade out, gap)
if VER == 'A':
    VIDEO = [(789, 834, 1), (851, 895, 1),          # mal realizado -> estudio (gancho)
             (0, 824, 1),                           # "Si quieres aprender ... casos como estos"
             (834, 851, 1),                         # HAIR STROKE para "y obtengas resultados"
             (897, 1628, 1)]                        # resto en sincronía hasta el final a cámara
    T_B1 = (45 + 44) / FPS
    T_B2 = T_B1 + 824 / FPS
    AUDIO = [(26.29, 27.47, .04, ['hook'], .006, .015, 0),     # "casos como estos"
             (27.63, 29.16, None, ['hook'], .012, .05, .035),  # "llegan todos los días a mi estudio"
             (0.0, 27.467, T_B1, ['main'], .03, .012, 0),      # cuerpo 1
             (880 / FPS, 54.4, T_B2, ['main'], .02, .04, 0)]   # "y obtengas resultados ..." -> fin
    BODY_START = T_B1
elif VER == 'B':
    VIDEO = [(1402, 1545, 1),                       # a cámara: "Si ya te dedicas ... cosmetóloga"
             (0, 1381, 1), (1381, 1397, 16 / 22),   # cuerpo (la última toma un poco más lenta: respiro)
             (1542, 1628, 1)]                       # a cámara: "comenta la palabra quiero ..."
    T_BODY = 143 / FPS
    T_END = (143 + 1381 + 22) / FPS
    AUDIO = [(1402 / FPS, 1545 / FPS, 0.0, ['hook', 'main'], .03, .03, 0),
             (0.0, 1396 / FPS, T_BODY, ['main'], .03, .015, 0),
             (1542 / FPS, 54.4, T_END, ['main'], .02, .04, 0)]
    BODY_START = T_BODY
else:
    sys.exit('version A|B')


def decode(af=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', SRC] + (['-af', af] if af else []) + ['-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).astype(np.float64)


def main():
    os.makedirs(OUT, exist_ok=True)
    segs = json.load(open(os.path.join(HERE, 'asr.json')))['segments']

    # ---- video: duración por pieza y cortes en la nueva línea de tiempo ----
    cuts, f, vmap = [], 0, []
    for a, b, sp in VIDEO:
        n = round((b - a) / sp)
        vmap.append([round(f / FPS, 4), round((f + n) / FPS, 4), round(a / FPS, 4), round(sp, 6)])
        if f: cuts.append(round(f / FPS, 3))
        for c in SRC_CUTS:
            if a / FPS + .02 < c < b / FPS - .02:
                cuts.append(round((f + (c * FPS - a) / sp) / FPS, 3))
        f += n
    vid_end = round(f / FPS, 3)

    # ---- audio: colocar segmentos (voz en off ecualizada para igualar el sonido directo) ----
    raw = decode()
    vo_eq = decode('highpass=f=90,bass=g=-4:f=180:w=0.7,equalizer=f=2500:t=q:w=1:g=3')
    meter = pyln.Meter(SR)
    l_vo = meter.integrated_loudness(vo_eq[:int(46.5 * SR)])
    l_cam = meter.integrated_loudness(raw[int(46.75 * SR):])
    cam_gain = 10 ** ((l_vo - l_cam) / 20)
    dur = round(vid_end + END_HOLD, 3)
    buf = np.zeros((int(dur * SR) + SR, 2))
    placed, prev_end = [], 0.0
    for a, b, t, roles, fin, fout, gap in AUDIO:
        if t is None: t = prev_end + gap
        x = (raw[int(a * SR):int(b * SR)] * cam_gain) if a >= CAM_FROM - .05 else vo_eq[int(a * SR):int(b * SR)].copy()
        n = len(x)
        x[:int(fin * SR)] *= np.linspace(0, 1, int(fin * SR))[:, None]
        if fout > 0: x[n - int(fout * SR):] *= np.linspace(1, 0, int(fout * SR))[:, None]
        i = int(round(t * SR)); buf[i:i + n] += x
        placed.append((a, b, t, roles)); prev_end = t + n / SR
    buf = buf[:int(dur * SR)]
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-',
                    '-c:a', 'pcm_s16le', os.path.join(OUT, 'vo.wav')], input=buf.astype(np.float32).tobytes(), check=True)

    # ---- palabras: posición nueva por rol (el gancho de A repite palabras del cuerpo) ----
    lists = {'main': [None] * len(segs), 'hook': [None] * len(segs)}
    for a, b, t, roles in placed:
        for i, w in enumerate(segs):
            m = (w['start'] + w['end']) / 2
            if a <= m <= b:
                s = max(t, w['start'] - a + t); e = min(t + b - a, w['end'] - a + t)
                for r in roles:
                    lists[r][i] = {'i': i, 't': w['text'], 's': round(s, 3), 'e': round(e, 3)}
    words = lists['main']
    speech_end = max(w['e'] for w in words if w)
    json.dump({'version': VER, 'dur': dur, 'vid_end': vid_end, 'cuts': sorted(set(cuts)), 'words': words,
               'hook': lists['hook'], 'vmap': vmap, 'body_start': round(BODY_START, 3), 'speech_end': round(speech_end, 3)},
              open(os.path.join(OUT, 'timeline.json'), 'w'), ensure_ascii=False)
    print(f'{VER}: video {vid_end}s, dur {dur}s, speech end {speech_end:.2f}, cam gain {20*np.log10(cam_gain):+.1f} dB, cuts {len(cuts)}')

    # ---- base_cut.mp4: concat exacto por cuadros (sobre una copia CFR: la fuente tiene huecos de tiempo) ----
    cfr = os.path.join(OUT, 'src_cfr.mp4')
    if not os.path.exists(cfr):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-vf', f'fps={FPS}', '-an', '-c:v', 'libx264',
                        '-crf', '8', '-preset', 'fast', '-pix_fmt', 'yuv420p', cfr], check=True)
    fc, parts = [], ''
    for k, (a, b, sp) in enumerate(VIDEO):
        chain = f'[0:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS'
        if sp != 1: chain += f',setpts=PTS/{sp:.6f},fps={FPS}'
        fc.append(chain + f'[v{k}]'); parts += f'[v{k}]'
    fc.append(parts + f'concat=n={len(VIDEO)}:v=1:a=0[v]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', cfr, '-filter_complex', ';'.join(fc), '-map', '[v]',
                    '-r', str(FPS), '-c:v', 'libx264', '-crf', '10', '-preset', 'fast', '-pix_fmt', 'yuv420p',
                    os.path.join(OUT, 'base_cut.mp4')], check=True)
    nf = int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries',
                             'stream=nb_read_frames', '-of', 'csv=p=0', os.path.join(OUT, 'base_cut.mp4')],
                            capture_output=True, text=True).stdout.strip())
    print('frames', nf, 'expected', round(vid_end * FPS))


if __name__ == '__main__':
    main()
