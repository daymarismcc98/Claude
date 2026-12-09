"""Mapa de caras por tiempo (5 fps) en coordenadas 1080x1920, incluyendo caras giradas (clientas acostadas).
Uso: PYTHONPATH=<opencv4> python3 face_map.py <outdir_version> <cascades_dir>  -> faces.json"""
import sys, os, json, subprocess, numpy as np, cv2
D, CASC = sys.argv[1], sys.argv[2]
fr = cv2.CascadeClassifier(os.path.join(CASC, 'haarcascade_frontalface_alt2.xml'))
pr = cv2.CascadeClassifier(os.path.join(CASC, 'haarcascade_profileface.xml'))
W0, H0 = 720, 1280
def det(g, minf=70):
    b = list(fr.detectMultiScale(g, 1.1, 6, minSize=(minf, minf)))
    b += list(pr.detectMultiScale(g, 1.1, 7, minSize=(minf + 10, minf + 10)))
    w = g.shape[1]
    b += [(w - x - ww, y, ww, hh) for x, y, ww, hh in pr.detectMultiScale(cv2.flip(g, 1), 1.1, 7, minSize=(minf + 10, minf + 10))]
    return b
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', os.path.join(D, 'base_cut.mp4'), '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=subprocess.PIPE)
faces, i = {}, 0
while True:
    buf = dec.stdout.read(W0 * H0)
    if len(buf) < W0 * H0: break
    if i % 6 == 0:
        g = cv2.equalizeHist(np.frombuffer(buf, np.uint8).reshape(H0, W0))
        bx = det(g)
        # girada 90° horario: (x',y') = (H0-1-y, x)  -> original x = y', y = H0-1-x'
        for x, y, w, h in det(cv2.rotate(g, cv2.ROTATE_90_CLOCKWISE)):
            bx.append((y, H0 - x - w, h, w))
        for x, y, w, h in det(cv2.rotate(g, cv2.ROTATE_90_COUNTERCLOCKWISE)):
            bx.append((W0 - y - h, x, h, w))
        for x, y, w, h in det(cv2.rotate(g, cv2.ROTATE_180)):
            bx.append((W0 - x - w, H0 - y - h, w, h))
        faces[round(i / 30, 3)] = [[int(v * 1.5) for v in f] for f in bx]
    i += 1
json.dump({str(k): v for k, v in faces.items()}, open(os.path.join(D, 'faces.json'), 'w'))
print(D, 'samples', len(faces), 'with faces', sum(1 for v in faces.values() if v))
