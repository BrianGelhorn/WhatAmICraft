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
Ejecutá exactamente:
PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.auto_produce --workers 1

Reglas estrictas:
1. Si la salida JSON devuelve status=\"skipped_max_pending\", terminá sin hacer nada más.
2. Si devuelve status=\"produced\", revisá la imagen indicada en contact_sheet para comprobar que no haya pantalla negra, texto cortado ni spoiler del bloque secreto en la portada.
3. Si detectás un problema visual grave, dejá la nota en el review.json del bloque y enviá una alerta breve al chat autorizado usando whatamicraft.studio.telegram_api.
4. Nunca publiques ni programes directamente desde acá: el video ya fue enviado a @minecraftquizmonitor_bot para aprobación humana.
5. Nunca sintetices más de 1 video por corrida."

LAB_PROMPT="Sos el taller creativo de piezas reutilizables de WhatAmICraft en la mini PC (0 créditos de ElevenLabs).
Objetivo: diseñar e implementar UNA pieza reutilizable nueva por corrida (alternando entre un remate tierno por familia estilo pollito/malvavisco en whatamicraft/engine/epilogues.py + epilogue_specs.py, o una animación de pista reutilizable en whatamicraft/engine/actions.py + block_rules.json).

Reglas estrictas:
1. NUNCA edites $REPO directamente. Creá un git worktree aislado en /tmp/wac-lab-<slug> con una rama nueva lab/<YYYYMMDD>-<slug> desde HEAD.
2. Leé whatamicraft/studio/roadmap.json y cualquier feedback guardado en ~/.local/share/whatamicraft/rejected/ o pending_scenes/ para evitar repetir errores.
3. Respetá las reglas editoriales: cero código hardcodeado para un solo bloque, un foco por vez, apoyo físico visible y cero cruces a Cairo desde módulos de pistas/specs.
4. Validá en el worktree usando bash $REPO/deploy/runtime.sh /usr/bin/python3:
   - python3 whatamicraft/studio/architecture.py debe salir con 0 hallazgos nuevos y 0 cruces a Cairo.
   - Los tests unitarios de epilogues/actions/architecture deben pasar en verde.
   - Renderizá 1 demo MP4 de un bloque real de esa familia con --voice off --workers 1 (0 créditos) y generá un contact sheet con ffmpeg para inspeccionarlo visualmente.
5. Solo si TODO pasa y el contact sheet se ve limpio, registrá el demo en ~/.local/share/whatamicraft/pending_scenes/<slug>/ llamando a review_queue.stage_scene_demo(...) y enviá a Telegram con:
   PYTHONPATH=$REPO bash $REPO/deploy/runtime.sh /usr/bin/python3 -m whatamicraft.studio.telegram_bot send-pending
6. Si falla cualquier validación, descartá el worktree y la rama temporal sin tocar producción."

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
    --description "Crea 1 escena o pista reutilizable nueva en un git worktree aislado (0 créditos), valida tests+arquitectura y manda demo a Telegram." \
    --cron "0 4 * * 2,5" \
    --tz "$TZ_NAME" \
    --session isolated \
    --model "openai/gpt-6.3-astra" \
    --fallbacks "openai/gpt-6-luna" \
    --timeout-seconds 1800 \
    --no-deliver \
    --message "$LAB_PROMPT"

echo "Registered automations:"
$OPENCLAW_BIN automations list
