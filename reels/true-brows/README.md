# Reel publicitario · Masterclass True Brows (DBÚ Academy)

Edición del reel de venta del curso con el branding de Dayma Beauty / DBÚ Academy:
negro + vino `#6B1B28` + crema, Inter Tight Bold (titulares) y Montserrat espaciada (etiquetas).

| Archivo | Qué hace |
|---|---|
| `asr.json` | Transcripción con tiempos por palabra de la voz en off |
| `build_captions.py` | Arma los subtítulos (bloques cortos, palabras clave en píldora vino) → `captions.json` |
| `overlay.html` | Todos los gráficos animados (gancho, tarjetas, lista de técnicas, CTA "Comenta QUIERO") como función `render(t)` |
| `render_overlay.js` | Renderiza `overlay.html` cuadro a cuadro (30 fps, PNG con transparencia) con Playwright |
| `audio.py` | Música original generada por código + efectos (whoosh, pop, impacto) + mezcla con la voz a −14 LUFS |
| `composite.py` | Video base → 1080×1920 con zooms en cada corte, destellos en cambios de sección, color, nitidez y cierre congelado |

## Volver a renderizar

```bash
npm install                                   # fuentes Inter Tight + Montserrat
pip install opencv-python-headless scipy pyloudnorm numpy
python3 build_captions.py
node render_overlay.js ov                     # 1290 cuadros de gráficos
python3 audio.py video_original.mov           # crea mix_music.wav y mix_nomusic.wav
python3 composite.py video_original.mov ov mix_music.wav reel_final.mp4
```

Los textos y tiempos de cada momento están en `window.render` dentro de `overlay.html`.
