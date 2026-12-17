# Guion, imagen y sonido

**Standard (Edición 10) es el único formato activo.** El motor es determinista y offline: lee datos locales, arma un plan validado, dibuja cuatro capas Cairo, sintetiza música/SFX con NumPy y codifica con FFmpeg. No consulta Minecraft ni un modelo durante el render.

## Pipeline Standard

| Etapa | Módulo representativo (dev) | Qué produce |
|---|---|---|
| Datos | `engine/data/` | Catálogo de fichas, reglas de pistas, paletas y base de Minecraft |
| Selección y dificultad | `engine/planning/` | Valida que una pista no delate la respuesta y estima embudo 3→2→1 |
| Guion y tiempos | `engine/script/quiz_cues.py` | Cues de 3 pistas, puentes, bloqueo, revelación y CTA |
| Fragmentos | `engine/script/fragments.py` | Movimiento y puesta en escena reutilizable por hecho |
| Formato | `engine/formats/formats.py` | `compile_quiz`: compila el episodio, elige plantilla de intro/remate y aplica variación |
| Validación de ritmo | `engine/quality/pacing_check.py` | Métricas y fallas de ritmo, lectura y continuidad sonora |
| Imagen | `engine/visual/` | Fondo, bloque/escena, efectos ASMR y textos/HUD |
| Sonido | `engine/sound/` | Música 116 BPM, SFX de biblioteca o síntesis, mezcla con voz |
| Ensamble | `engine/production/` | Renderiza frames por memoria compartida y escribe MP4 con FFmpeg |
| Control | `engine/quality/verify.py` | Comprueba el archivo final entregado |

En producción el árbol es plano (`whatamicraft/engine/*.py`), no los paquetes de dev. El contrato funcional se parece, pero las rutas y la compatibilidad de opciones deben verificarse antes de suponer equivalencia. Ver [Producción frente a desarrollo](versiones.md).

## Ritmo y estructura

- **Duración:** entre 15 y 30 segundos, 30 fps, 1080×1920 (existe variante de borrador a 540×1920 para revisión), video H.264 `yuv420p` y audio AAC estéreo.
- **Estructura:** intro con bloque misterioso, tres pistas con puntaje 3, 2 y 1, ventana de recuerdo (“Got it?”), revelación del bloque y llamada a comentar puntaje.
- **Pistas:** tres hechos verificados por episodio. El catálogo puede fijar orden para bloques especiales como `note_block` y `daylight_detector`; en el resto se ordena de mayor a menor dificultad.
- **Ritmo cognitivo:** `pacing_check` valida velocidad de habla (135–205 WPM), pausas de procesamiento, separación entre pistas, ventana de recuerdo, permanencia mínima en pantalla, velocidad de lectura de textos y continuidad de audio. El render no avanza si el plan falla.
- **Voz:** Alex se sintetiza fuera del motor (`voice_synth`) y el motor lee el WAV y los tiempos cacheados. Sin toma disponible, puede renderizar instrumental con `voice=off`; en producción el flujo pide la voz antes.
- **Foco visual:** cada pista tiene una sola acción visible y un apoyo físico; los tiempos, curvas y posiciones son deterministas a partir de la ficha, la variante y semillas estables.

## Las cuatro capas visuales

`quiz_layers.compose_frame` compone cada cuadro en cuatro pasos inspeccionables:

1. **Fondo:** cielo, resplandor temático, horizonte de vóxeles y borde de caverna con parallax.
2. **Sujeto:** cubo misterioso, lente macro, escena animada de la pista o espécimen revelado.
3. **Efectos:** rayos, aura, burbujas/brasas, anillo de foco, carga de bloqueo y corchetes de revelación.
4. **Overlay:** titulares, HUD de tres pistas, marcador de puntaje y CTA.

El audio tiene buses separados: música, SFX y voz. La música usa kalimba/marimba, sub-bajo y shaker a 116 BPM; los acentos usan la biblioteca privada si existe o síntesis local. Con voz, la música y los SFX bajan por sidechain para no tapar las pistas.

## Entradas y salidas de una generación

La CLI del generador permite producir un bloque a un directorio local sin tocar inventario ni publicar. Por ejemplo:

```bash
python3 -m whatamicraft.engine.generate --block magma_block --out local/prototipos/test-magma
```

Produce un trío:

- `WhatAmICraft-<bloque>.json`: ficha, edición, `style`, `seconds`, `bpm`, líneas, hechos, intro, remate, `fragments`, variante y `source_hash`.
- `WhatAmICraft-<bloque>.png`: portada 1080×1920.
- `WhatAmICraft-<bloque>.mp4`: video validado.
- En dev y en el flujo de revisión también se genera `WhatAmICraft-<bloque>.source.zip` con las fuentes del motor que produjeron el render; no contiene voces, texturas, audio ni secretos. Se archiva por hash en `fragment-library/sources/` al pasar a revisión, pero no se descomprime ni ejecuta automáticamente.
- `contact-sheet.png`: vista 3×2 de control visual, generada por el flujo de producción.

## Variantes, portadas e intros

- **Thumbnails:** seis estilos (`split_peek`, `macro_zoom`, `versus_bait`, `danger_clue`, `close_up`, `case_file`) más la original. El título y el gancho se derivan de la ficha; `copy_gen`/Studio validan que no haya spoilers y permiten cambiar la portada antes de publicar. El MP4 puede reincrustar el cuadro 0 de la portada elegida antes de subirlo.
- **Intros:** recetas con concepto, texto y tiempos; el guion se reajusta (`retime`) al introducir la intro y se vuelve a validar. `intro_lab` permite reservar, previsualizar y fijar intros; las demos se revisan por Telegram.
- **Remates:** piezas reutilizables por familia o rasgo; `epilogue_specs` y `visual/epilogues.py` eligen una compatible. El taller creativo puede proponer nuevos remates.
- **Variación:** `--variation` controla la puesta en escena y la semilla; no garantiza un archivo idéntico bit a bit. Para conservar una pieza revisada se pasan variante, intro, remate y toma anteriores.

## Validación de salida

`verify.py` inspecciona el MP4 final con `ffprobe`/`ffmpeg`: códecs, resolución, relación 9:16, duración, tasa de cuadros, audio, y decodificación de video y audio para rechazar tramos negros, congelados o silenciosos. `inventory.validate` además exige portada 1080×1920, ficha igual al catálogo actual, `draft` desactivado y Edición 10 Standard antes de aceptar un archivo para revisión o publicación.

Estas comprobaciones no reemplazan la revisión humana de contenido, texto, spoilers o encuadre: por eso todo render termina en revisión.
