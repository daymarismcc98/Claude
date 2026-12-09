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

## Versión 3 (`v4/`): reestructurada para vender, sin efectos excesivos

- **Gancho:** abre con "Si te da miedo cometer algún error con tu cliente, lo evitaremos antes de que pase"
  sobre un montaje de los mejores resultados; el texto "¿Te da miedo equivocarte con tu clienta?" está desde el primer cuadro.
- Luego el resto en su orden; la voz se une en "…contigo. Así que | si quieres ser parte…" (verificado con transcripción).
- Subtítulos por frase (sin rebotes), solo dos tarjetas (pasos y técnicas), sin destellos ni zooms bruscos.
- Música suave: la percusión entra con el título; solo clics de tecleo en "QUIERO" y ticks muy suaves en la lista.

```bash
python3 v4/build_v4.py video_original.mov salida/      # corte base, voz reensamblada y timeline.json
python3 v4/audio_v4.py salida/vo.wav salida/timeline.json
node v4/render_v4.js salida/timeline.json salida/ov
python3 v4/composite_v4.py salida/base_cut.mp4 salida/ov mix_music.wav reel.mp4 salida/timeline.json
```

## Versión 5 (`v5/`): nuevo guion (voz en off + cierre a cámara), dos ganchos

El video nuevo tiene la voz en off sobre tomas del curso y el cierre grabado a cámara con sonido directo.
Se arman dos versiones con el mismo cuerpo y distinto gancho:

- **A — "Casos como estos llegan todos los días a mi estudio"** sobre el microblading mal realizado y luego el estudio.
  En el cuerpo se quita la repetición: "Para que evites casos como estos | y obtengas resultados como estos".
  Termina a cámara: "Si ya te dedicas al mundo de la belleza… comenta la palabra quiero…".
- **B — Ella a cámara: "Si ya te dedicas al mundo de la belleza, realizas cejas, pestañas o eres cosmetóloga"**
  y sigue "si quieres aprender micropigmentación…"; cierra a cámara con "comenta la palabra quiero…".

Las uniones de voz se verificaron transcribiendo la voz reensamblada. La fuente tiene huecos de tiempo en el video,
así que `build_v5.py` trabaja sobre una copia a 30 fps exactos para que la parte a cámara quede sincronizada.
La voz en off se ecualiza y el sonido directo se iguala en volumen para que no se note el cambio de micrófono.

Gráficos: subtítulos por frase con palabra clave, tarjetas "No es solo", "Necesitas comprender", título True Brows,
"True Brows te ayudará a", el llamado a profesionales con etiquetas (cejas · pestañas · cosmetóloga) y el CTA "Comenta QUIERO".
Sin logo de DBÚ Academy (a pedido): solo @daymabeauty en la tarjeta final.
**Sin tapar caras:** en `overlay_v5.html` hay una tabla `FACES` con las franjas donde hay caras en cada toma
(anotada a mano, revisada con `face_map.py`/`face_check.py`). Cada subtítulo elige la posición libre más cercana a la
habitual; el texto a cámara y el CTA van debajo del mentón; el cierre ya no desenfoca la cara (`composite_v5.py`).

```bash
python3 v5/build_v5.py video_nuevo.mov A salida_A/     # o B
python3 v5/audio_v5.py salida_A/vo.wav salida_A/timeline.json      # (ejecutar dentro de salida_A/)
node v5/render_v5.js salida_A/timeline.json salida_A/ov
python3 v5/composite_v5.py salida_A/base_cut.mp4 salida_A/ov mix_music.wav reel_A.mp4 salida_A/timeline.json
```
