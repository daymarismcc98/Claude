"""Comprueba que textos y tarjetas no tapen caras: detecta caras en base_cut.mp4 (5 fps),
renderiza el overlay en esos instantes y reporta solapes. Uso:
python3 face_check.py <outdir_version> <cascades_dir> [--render]"""
import sys, os, json, subprocess, numpy as np, cv2
D, CASC = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
fr = cv2.CascadeClassifier(os.path.join(CASC, 'haarcascade_frontalface_alt2.xml'))
pr = cv2.CascadeClassifier(os.path.join(CASC, 'haarcascade_profileface.xml'))
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', os.path.join(D, 'base_cut.mp4'), '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=subprocess.PIPE)
faces, i = {}, 0
while True:
    b = dec.stdout.read(720 * 1280)
    if len(b) < 720 * 1280: break
    if i % 6 == 0:
        g = cv2.equalizeHist(np.frombuffer(b, np.uint8).reshape(1280, 720))
        bx = list(fr.detectMultiScale(g, 1.1, 6, minSize=(70, 70)))
        bx += list(pr.detectMultiScale(g, 1.1, 7, minSize=(80, 80)))
        bx += [(720 - x - w, y, w, h) for x, y, w, h in pr.detectMultiScale(cv2.flip(g, 1), 1.1, 7, minSize=(80, 80))]
        faces[round(i / 30, 3)] = [[int(v * 1.5) for v in f] for f in bx]
    i += 1
times = sorted(faces)
json.dump({str(k): v for k, v in faces.items()}, open(os.path.join(D, 'faces.json'), 'w'))
print('frames with faces:', sum(1 for t in times if faces[t]), '/', len(times))
tdir = os.path.join(D, 'fc')
subprocess.run(['node', os.path.join(HERE, 'render_v5.js'), os.path.join(D, 'timeline.json'), tdir,
                ','.join(f'{t:.2f}' for t in times if faces[t])], check=True)
bad = []
for t in times:
    for (x, y, w, h) in faces[t]:
        ov = cv2.imread(os.path.join(tdir, f't_{t:.2f}.png'), cv2.IMREAD_UNCHANGED)
        m = ov[max(0, y):y + h, max(0, x):x + w, 3] > 150
        frac = m.mean() if m.size else 0
        if frac > .01: bad.append((t, [x, y, w, h], round(float(frac), 3)))
for b in bad: print('SOLAPE', b)
json.dump(bad, open(os.path.join(D, 'face_overlaps.json'), 'w'))
print('total overlaps:', len(bad))
