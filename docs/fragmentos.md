# Standard: revisión por fragmento

En el Studio en vivo: **Publicaciones → Revisión por partes**. Elegí un video pendiente y un tramo. En Telegram: **Revisar por partes**, elegí una parte y respondé al mensaje del bot. Para videos sin tiempos guardados se muestra el video entero. El hook es el arranque de la intro (hasta 1,5 s); el outro incluye el pedido de puntaje y el remate. Portada y copy son objetivos editoriales, no tramos del MP4.

Las notas se guardan por bloque y SHA-256 del MP4 en fragment-review.sqlite3. El bot agrupa las notas pendientes de esa versión en su siguiente ciclo; necesita estar activo para procesarlas. No se trasladan automáticamente a otro render. Si la versión cambia, revisá las notas anteriores antes de volver a pedir el ajuste. La aceptación sigue siendo exclusiva de Telegram.

## Código y reproducción

El generador devuelve además del trío un archivo .source.zip: no lo descartes al mover el resultado. Incluye las fuentes y reglas del motor que ejecutó el render, sin voces, texturas, secretos ni archivos de audio. No se ejecuta ni se descomprime automáticamente. Al enviar a revisión, se conserva en el directorio de datos:

- fragment-library/sources/<source_hash>.zip
- fragment-library/versions/<bloque>/<sha256-del-mp4>.json

Los manifiestos contienen los tiempos, la acción, su fila y el programa de movimiento. Cada generación elige otra semilla; para ajustar una pieza, conservá --variation, la intro, el remate y la toma de la versión anterior. Para reemplazar un pendiente, pasá expected_revision al llamar a stage_video. La semilla controla la puesta en escena, no garantiza identidad binaria de todo el archivo.

## Reutilizar en otro bloque

Ejemplo con el manifiesto de un video previo y una ficha nueva:

```python
import json
from whatamicraft.engine.formats.formats import compile_quiz

parts = json.loads(manifest.read_text())['fragments']
(frame, audio), meta = compile_quiz(card, reuse={'clue2': parts['clue1']})
```

Se copia movimiento, dirección e intensidad. La acción la resuelve la ficha de destino: no se copian texto, textura, sonido ni propiedades de otro bloque. Las escenas específicas se registran como funciones parametrizadas por acción. Para una pista verificada sin dibujante, el motor genera un diagrama cinético del texto; no inventa una interacción de Minecraft. Si se necesita una demostración nueva, pedila por fragmento y validala con dos bloques compatibles.

## Historial e ideas

En Studio: Publicaciones → Historial e ideas. En Telegram: /historial. Crear una idea propone tres pistas del catálogo y no ejecuta un render. La nota es una referencia editorial; para cambiar lo narrado, editá las pistas en inglés. Continuar deja el intento en cola para el proceso de Telegram. Pausar retira un trabajo que aún no arrancó. Papelera es reversible y no borra publicaciones, pendientes ni código compartido.

Los intentos de auto_produce viven en el directorio de datos, en attempts/<id>. El estado se escribe por reemplazo atómico y un bloqueo de sistema evita dos ejecuciones del mismo intento. Un proceso interrumpido queda pausado. Se conserva el guion, la voz, la intro, la variante y cada salida de render, incluso después de cerrar Studio. Los intentos anteriores al sistema sin archivos recuperables no tienen puntos de reanudación.

- Si falla el render, se vuelve a renderizar el video desde el guion y audio guardados, no desde un fotograma parcial.
- Si falla el título o la entrega se conserva el render.
- Corregir pistas invalida la toma y los pasos siguientes; la voz corregida se guarda separada de la caché compartida.
- Cambiar intro o portada repite el render, no la voz. Una vez enviado a revisión usá los comentarios por fragmento.
- En la CLI de producción: python3 -m whatamicraft.studio.auto_produce --resume ID. No se publica ni se programa desde el historial.
