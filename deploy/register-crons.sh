#!/usr/bin/env bash
# Register or recreate the 2 WhatAmICraft OpenClaw automations on the mini PC.
set -euo pipefail

OPENCLAW_BIN="${OPENCLAW_BIN:-/srv/minecraft-videos/openclaw/runtime/node /srv/minecraft-videos/openclaw/runtime/node_modules/openclaw/dist/index.js}"
REPO="${WAC_REPO:-$HOME/WhatAmICraft}"
TZ_NAME="America/Argentina/Buenos_Aires"

# Remove previous versions of these two jobs if re-running
existing=$($OPENCLAW_BIN automations list --json 2>/dev/null || echo '[]')
for job_name in whatamicraft-daily-video whatamicraft-creative-lab; do
    ids=$(python3 -c "
import json, sys
try:
    raw = json.loads(sys.argv[1])
    items = raw if isinstance(raw, list) else raw.get('jobs', raw.get('data', []))
    for item in items:
        if isinstance(item, dict) and item.get('name') == sys.argv[2] and item.get('id'):
            print(item['id'])
except Exception:
    pass
" "$existing" "$job_name")
    for id in $ids; do
        $OPENCLAW_BIN automations rm "$id" >/dev/null 2>&1 || true
    done
done

DAILY_PROMPT="Sos el agente de producción diaria de WhatAmICraft en la mini PC.
Seguí estos pasos en orden:

1. Ejecutá exactamente:
PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.auto_produce --no-ai-copy --no-send
(Esto delega automáticamente el render al nodo Lenovo configurado en ~/.config/whatamicraft/render.env.)

2. Si la salida JSON devuelve status=\"skipped_max_pending\", terminá sin hacer nada más.

3. Si devuelve status=\"produced\" (con key, staged.lines, staged.shots, staged.epilogue_id y recent_copy):
   a) Generá con tu propio criterio creativo un TÍTULO y una DESCRIPCIÓN DINÁMICA en inglés para YouTube Shorts, Instagram Reels, TikTok y Facebook Reels:
      - CERO SPOILERS: jamás menciones el nombre del bloque secreto (ni en título, ni en descripción, ni en hashtags).
      - Título (35–85 caracteres, 1 sola línea): gancho fresco, curioso y acorde a las pistas/mecánica del bloque; distinto a recent_copy.
      - Descripción (2–3 líneas cortas y dinámicas + línea en blanco + 4–5 hashtags rotados incluyendo #shorts y #minecraft, sin spoilers): línea 1 engancha con la sensación/dificultad de las pistas; línea 2 invita a comentar de forma variada (sin copiar fórmulas repetidas de recent_copy).
   b) Guardá y validá ese copy ejecutando:
      PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.copy_gen save --key \"<key>\" --title \"<titulo>\" --caption \"<descripcion>\" --source \"ai:openai/gpt-6-luna\"
      (Si copy_gen rechaza por spoiler o repetición, reescribilo y volvé a guardar hasta que pase.)
   c) Revisá la imagen indicada en contact_sheet para comprobar que no haya pantalla negra, texto cortado ni spoiler del bloque secreto en la portada. Si detectás un problema visual grave, dejá una nota en review.json.
   d) Enviá el video junto con su título y descripción a Telegram ejecutando:
      PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.telegram_bot send-pending

Reglas estrictas:
- Nunca publiques ni programes directamente desde acá: el usuario aprobará video + título + descripción en @minecraftquizmonitor_bot.
- Nunca sintetices más de 1 video por corrida."

LAB_PROMPT="Sos el taller creativo de piezas reutilizables de WhatAmICraft en la mini PC (0 créditos de ElevenLabs).
Objetivo: diseñar e implementar UNA pieza reutilizable nueva por corrida (alternando entre un remate tierno por familia estilo pollito/malvavisco en whatamicraft/engine/visual/epilogues.py + whatamicraft/engine/script/epilogue_specs.py —podés tomar uno de PLANNED_EPILOGUE_SPECS— o una animación de pista reutilizable en whatamicraft/engine/visual/shots/ + whatamicraft/engine/data/block_rules.json).

Reglas estrictas:
1. NUNCA edites $REPO directamente. Creá un git worktree persistente (fuera de /tmp para sobrevivir reinicios) en ~/.local/share/whatamicraft/lab-worktrees/<slug> (creando el directorio padre con mkdir -p) con una rama nueva lab/<YYYYMMDD>-<slug> desde HEAD.
2. Leé whatamicraft/studio/roadmap.json y cualquier feedback guardado en ~/.local/share/whatamicraft/rejected/ o pending_scenes/ para evitar repetir errores.
3. Respetá las reglas editoriales: cero código hardcodeado para un solo bloque, un foco por vez, apoyo físico visible, movimiento continuo en TODOS los segundos (para superar el control frames.std > 1 de verify.py) y cero cruces a Cairo desde módulos de pistas/specs.
4. Ciclo de validación y refinamiento RÁPIDO (NO descartes al primer fallo — refiná hasta 3 iteraciones hasta que pase todo en verde):
   Usando bash $REPO/deploy/runtime.sh /usr/bin/python3:
   - python3 whatamicraft/studio/architecture.py (SIN --strict) debe salir con código 0 (0 hallazgos nuevos y 0 cruces a Cairo; las líneas 'Conocido cycle:' son el baseline histórico esperado y NO bloquean).
   - Los tests unitarios de epilogues/actions/animation/roadmap/architecture deben pasar en verde.
   - ANTES de renderizar, hacé un git commit de avance (WIP) en la rama lab/<YYYYMMDD>-<slug> para que nunca se pierda código si se interrumpe la corrida.
   - Para iterar y validar movimiento rápido (delegando el render al nodo Lenovo si está configurado), renderizá primero en borrador usando remote_render desde $REPO (PYTHONPATH=$REPO siempre provee whatamicraft.studio.remote_render aunque trabajes en el worktree):
     PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.remote_render render-video --repo ~/.local/share/whatamicraft/lab-worktrees/<slug> --block <bloque> --draft --voice off --keep-failed --out <out_dir> (agregando --natural-pulse --epilogue <id> si es un remate).
   - verify.py imprime exactamente qué segundos fallaron (std <= 1 o luma <= 4) y --keep-failed conserva <base>-failed.mp4 (sincronizado de vuelta a <out_dir>) para sacar contact sheet con ffmpeg sin re-renderizar.
   - Si falla un test, verify.py o el contact sheet se ve flojo, NO borres el ensayo: refiná la animación/código, commiteá el ajuste y volvé a validar con --draft (hasta 3 rondas).
   - Recién cuando el borrador --draft + verify.py + contact sheet estén 100% en verde, hacé UN ÚNICO render final en 1080x1920 (mismo comando remote_render render-video sin --draft, con --keep-failed).
5. Cuando TODO pase en verde y el contact sheet se vea limpio:
   - Commiteá tus cambios finales en la rama lab/<YYYYMMDD>-<slug> del worktree.
   - Registrá el demo en ~/.local/share/whatamicraft/pending_scenes/<slug>/ llamando a:
     review_queue.stage_scene_demo(Path.home()/'.local/share/whatamicraft', '<slug>', Path('<mp4>'), title='<titulo>', kind='<remate|pista>', branch='lab/<YYYYMMDD>-<slug>', worktree=str(Path.home()/'.local/share/whatamicraft/lab-worktrees/<slug>'), families=[...], summary='<resumen>', tests_ok=True)
   - Enviá a Telegram con: PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.telegram_bot send-pending
6. Si tras 3 rondas de refinamiento sigue fallando alguna validación (verify.py, test o contact sheet):
   - NO borres la rama ni el worktree y NO toques $REPO.
   - Commiteá el avance actual en la rama lab/<YYYYMMDD>-<slug>.
   - Usá el MP4 conservado por --keep-failed (o el último borrador) y stagealo con:
     review_queue.stage_scene_demo(Path.home()/'.local/share/whatamicraft', '<slug>', Path('<mp4>'), title='<titulo>', kind='<remate|pista>', branch='lab/<YYYYMMDD>-<slug>', worktree=str(Path.home()/'.local/share/whatamicraft/lab-worktrees/<slug>'), families=[...], summary='<resumen>', tests_ok=False, failure_reason='<qué falló exactamente>')
   - Enviá igual a Telegram con: PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.telegram_bot send-pending
   Así el usuario ve el render, lee qué falló y puede responder con un prompt de feedback para que lo modifiques."

echo "Creating cron 1: whatamicraft-daily-video (10:00 ART daily, openai/gpt-6-luna)..."
$OPENCLAW_BIN automations add \
    --name "whatamicraft-daily-video" \
    --display-name "WhatAmICraft · Video diario (Alex + Telegram)" \
    --description "Genera 1 video Quiz nuevo con ElevenLabs Alex (respetando max_pending=3) y lo envía a Telegram para aprobar y programar." \
    --cron "0 10 * * *" \
    --tz "$TZ_NAME" \
    --session isolated \
    --model "openai/gpt-6-luna" \
    --fallbacks "openai/gpt-6.3-astra" \
    --timeout-seconds 900 \
    --no-deliver \
    --message "$DAILY_PROMPT"

echo "Creating cron 2: whatamicraft-creative-lab (Tue/Fri 04:00 ART, openai/gpt-6.3-astra)..."
$OPENCLAW_BIN automations add \
    --name "whatamicraft-creative-lab" \
    --display-name "WhatAmICraft · Taller de escenas y pistas reutilizables" \
    --description "Crea 1 escena o pista reutilizable nueva en un git worktree persistente (0 créditos), valida en borrador+1080p y manda demo a Telegram." \
    --cron "0 4 * * 2,5" \
    --tz "$TZ_NAME" \
    --session isolated \
    --model "openai/gpt-6.3-astra" \
    --fallbacks "openai/gpt-6-luna" \
    --timeout-seconds 3600 \
    --no-deliver \
    --message "$LAB_PROMPT"

echo "Registered automations:"
$OPENCLAW_BIN automations list
