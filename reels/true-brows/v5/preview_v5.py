import sys, subprocess, numpy as np, os
from PIL import Image
base, ov_dir, times, dst = sys.argv[1], sys.argv[2], sys.argv[3].split(','), sys.argv[4]
dur = float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',base],capture_output=True,text=True).stdout)
tiles = []
for t in times:
    t = float(t); st = min(t, dur - .06)
    raw = subprocess.run(['ffmpeg','-v','error','-ss',f'{st:.3f}','-i',base,'-frames:v','1','-vf','scale=1080:1920','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
    b = Image.fromarray(np.frombuffer(raw,np.uint8).reshape(1920,1080,3)).convert('RGBA')
    ov = Image.open(os.path.join(ov_dir, f't_{t:.2f}.png')).convert('RGBA')
    tiles.append(Image.alpha_composite(b, ov).convert('RGB').resize((360,640)))
cols = min(len(tiles), 6); rows = (len(tiles)+cols-1)//cols
sheet = Image.new('RGB', (cols*360, rows*640))
for i, im in enumerate(tiles): sheet.paste(im, ((i%cols)*360, (i//cols)*640))
sheet.save(dst)
