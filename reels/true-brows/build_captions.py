import json, re, os
d = json.load(open(os.path.join(os.path.dirname(__file__), 'asr.json')))
toks = d['text'].split()
words = [{'t': tok, 's': round(seg['start'], 3), 'e': round(seg['end'], 3)} for tok, seg in zip(toks, d['segments'])]
def norm(s): return re.sub(r'[^\wáéíóúñü]', '', s.lower())
# hand-made chunks per caption window; *word* = keyword (vino pill)
SPEC = [
 (3.2, 6.66, ["AQUÍ PRIORIZAMOS", "QUE SALGAS *SEGURA*", "Y QUE SEPAS", "QUÉ HACER", "CON *CADA* *CLIENTE*"]),
 (8.8, 10.7, ["DESDE EL *DÍA* *UNO*", "TENDRÁS *TODO*", "LO *NECESARIO*"]),
 (24.78, 27.16, ["MI MÉTODO", "*ADAPTABLE*", "QUE VA A HACER", "QUE TUS CLIENTAS", "TE *AMEN*"]),
 (31.5, 36.7, ["ESTARÉ", "DE *PRINCIPIO*", "A *FIN* *CONTIGO*", "ASÍ QUE SI", "TE DA *MIEDO*", "DE COMETER", "ALGÚN *ERROR*", "CON TU CLIENTE", "LO *EVITAREMOS*", "ANTES DE QUE PASE"]),
]
chunks = []
for a, b, phrases in SPEC:
    pool = [w for w in words if a - 0.05 <= w['s'] < b]
    i = 0
    for ph in phrases:
        ws = []
        for tok in ph.split():
            key = tok.startswith('*')
            t = tok.strip('*')
            w = pool[i]; i += 1
            assert norm(w['t']) == norm(t), (w['t'], t)
            ws.append({'t': t, 's': w['s'], 'e': w['e'], 'k': key})
        chunks.append({'win_end': b, 'w': ws})
    assert i == len(pool), (a, i, len(pool))
for c in chunks:
    c['s'] = c['w'][0]['s']
for j, c in enumerate(chunks):
    nxt = chunks[j+1]['w'][0]['s'] if j+1 < len(chunks) else 99
    c['e'] = round(min(nxt, c['w'][-1]['e'] + 0.45, c.pop('win_end')), 3)
json.dump({'words': words, 'chunks': chunks}, open(os.path.join(os.path.dirname(__file__), 'captions.json'), 'w'), ensure_ascii=False)
for c in chunks: print(f"{c['s']:6.2f}-{c['e']:6.2f}  " + ' '.join(('*' if w['k'] else '') + w['t'] for w in c['w']))
