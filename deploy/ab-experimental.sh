#!/usr/bin/env bash
# Add the experimental director only; never remove or rewrite unrelated jobs.
set -euo pipefail
repo="${WAC_REPO:-$HOME/WhatAmICraft}"
cli="${OPENCLAW_BIN:-$HOME/.local/bin/openclaw}"
name=whatamicraft-hook-b
exists=$("$cli" automations list --json | python3 -c 'import json,sys; r=json.load(sys.stdin);print(sum(j.get("name")==sys.argv[1] for j in (r if isinstance(r,list) else r["jobs"])))' "$name")
if [[ "$exists" != 0 ]]; then echo "Already registered: $name ($exists)"; exit 0; fi
prompt=$(sed "s|@REPO@|$repo|g;s/editorial brief$/editorial brief --arm B/" "$repo/deploy/daily-prompt.txt")
prompt+="
Variante B de Standard. La reacción del pollito abre a la primera acción real. Salvo fixed_order, elegí primero la acción más clara en movimiento que genere curiosidad sin revelar el bloque. Ninguna pista de recorte, lupa ni fragmento de textura. Si sale skipped_already_attempted, terminá sin reintentar. No cambies archivos del motor ni la agenda."
"$cli" automations add --name "$name" --cron '0 8 * * *' --tz America/Argentina/Buenos_Aires \
 --session isolated --model openai/gpt-6.3-astra --fallbacks openai/gpt-6-luna \
 --timeout-seconds 1800 --no-deliver --message "$prompt"
