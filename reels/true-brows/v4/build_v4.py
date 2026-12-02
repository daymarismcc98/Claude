"""Versión 4 (criterio propio): reestructura el reel para vender.
- Gancho: "Si te da miedo cometer algún error con tu cliente, lo evitaremos antes de que pase"
  sobre un montaje de los mejores resultados.
- Luego el resto en su orden original; se une "...contigo. Así que | si quieres ser parte..."
Genera: base_cut.mp4 (720x1280 sin efectos), vo.wav (voz reensamblada), timeline.json (palabras y cortes)."""
import json, subprocess, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else HERE
FPS = 30
DUR = 42.6

# ---- video (frames de la fuente) ----
HOOK_CLIPS = [(560, 600), (634, 647), (618, 634), (709, 724), (791, 824)]  # trazos, guantes, powder, modelo, resultado
SEG2_V = (6, 990)        # 0.20s -> 33.0s (termina justo en un corte)
SEG3_V = (1112, 1242)    # 37.067s -> fin
VCLIPS = HOOK_CLIPS + [SEG2_V, SEG3_V]

# ---- audio (segundos de la fuente) ----
A_HOOK = (33.115, 36.72)   # "Si te da miedo ... antes de que pase."
A_SEG2 = (0.20, 33.115)    # "Así es nuestra masterclass ... contigo. Así que"
A_SEG3 = (37.05, 41.35)    # "si quieres ser parte ... información restante."
T_HOOK, T_SEG2 = 0.05, 3.90
T_SEG3 = T_SEG2 + (A_SEG2[1] - A_SEG2[0])

def new_time(i, s):
    if 121 <= i <= 137: return s - A_HOOK[0] + T_HOOK
    if 0 <= i <= 120:   return s - A_SEG2[0] + T_SEG2
    if 140 <= i <= 156: return s - A_SEG3[0] + T_SEG3
    return None  # "Así que" repetido (138-139) se elimina

def main():
    words = json.load(open(os.path.join(HERE, '..', 'captions.json')))['words']
    nw = []
    for i, w in enumerate(words):
        s = new_time(i, w['s'])
        nw.append(None if s is None else {'i': i, 't': w['t'], 's': round(s, 3), 'e': round(new_time(i, w['e']), 3)})

    # cortes en la nueva línea de tiempo
    src_cuts = [1.733, 2.2, 3.267, 4.367, 6.1, 6.8, 7.967, 9.367, 9.9, 10.467, 11.4, 12.0, 13.333, 14.4, 15.8, 16.467,
                18.067, 18.633, 20.0, 20.567, 21.133, 21.567, 23.6, 24.133, 26.333, 27.467, 28.967, 30.3, 30.867,
                31.567, 33.0, 34.133, 35.333, 36.067, 37.067, 37.4, 38.433, 38.833, 39.733, 40.167]
    cuts, f = [], 0
    for a, b in HOOK_CLIPS:
        f += b - a; cuts.append(round(f / FPS, 3))
    s2 = f
    cuts += [round((c * FPS - SEG2_V[0] + s2) / FPS, 3) for c in src_cuts if SEG2_V[0] / FPS < c < SEG2_V[1] / FPS - .01]
    f += SEG2_V[1] - SEG2_V[0]; s3 = f
    cuts += [round(s3 / FPS, 3)]
    cuts += [round((c * FPS - SEG3_V[0] + s3) / FPS, 3) for c in src_cuts if SEG3_V[0] / FPS + .01 < c < SEG3_V[1] / FPS]
    f += SEG3_V[1] - SEG3_V[0]
    vid_end = round(f / FPS, 3)
    json.dump({'dur': DUR, 'vid_end': vid_end, 'cuts': sorted(set(cuts)), 'words': nw,
               't_seg2': T_SEG2, 't_seg3': T_SEG3}, open(os.path.join(OUT, 'timeline.json'), 'w'), ensure_ascii=False)
    print('video end', vid_end, 'seg3 audio at', round(T_SEG3, 3), 'cuts', len(cuts))

    # base_cut.mp4: concat exacto por frames
    parts = []; fc = []
    for k, (a, b) in enumerate(VCLIPS):
        fc.append(f'[0:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[v{k}]')
        parts.append(f'[v{k}]')
    fc.append(''.join(parts) + f'concat=n={len(VCLIPS)}:v=1:a=0[v]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-filter_complex', ';'.join(fc), '-map', '[v]',
                    '-r', str(FPS), '-c:v', 'libx264', '-crf', '10', '-preset', 'fast', '-pix_fmt', 'yuv420p',
                    os.path.join(OUT, 'base_cut.mp4')], check=True)

    # vo.wav: voz reensamblada con micro-fundidos
    def seg(k, a, b, t, fin=.008, fout=.02):
        d = b - a
        return (f'[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d={fin},afade=t=out:st={d - fout:.3f}:d={fout},'
                f'adelay={int(t * 1000)}|{int(t * 1000)},apad=whole_dur={DUR}[a{k}]')
    fa = [seg(0, *A_HOOK, T_HOOK), seg(1, *A_SEG2, T_SEG2, fin=.02, fout=.004), seg(2, *A_SEG3, T_SEG3, fin=.006, fout=.05)]
    fa.append('[a0][a1][a2]amix=inputs=3:normalize=0,atrim=0:%s[a]' % DUR)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-filter_complex', ';'.join(fa), '-map', '[a]',
                    '-ar', '44100', '-ac', '2', os.path.join(OUT, 'vo.wav')], check=True)

if __name__ == '__main__':
    main()
