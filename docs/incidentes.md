# Diagnóstico

Estas comprobaciones son de solo lectura. No reinicies servicios, no lances renders, no ejecutes `send-pending`, no reintentes publicaciones y no borres archivos hasta tener evidencia y autorización. No pegues tokens, `accounts.json`, `telegram.json`, `render.env` ni cuerpos de mensajes privados en el diagnóstico.

## Cuadro rápido

| Síntoma | Empezar por |
|---|---|
| Studio no abre o da error de conexión | [Servicios y Studio](#servicios-y-studio) |
| Un video no sale o falla el render remoto | [Lenovo no responde](#lenovo-no-responde) |
| El bot no contesta o no llega el pendiente | [Bot Telegram](#bot-telegram) |
| La tarea diaria no se ejecutó | [OpenClaw y automatizaciones](#openclaw-y-automatizaciones) |
| Un post quedó trabado, duplicado o en review | [Publicaciones trabadas](#publicaciones-trabadas) |
| La mini PC va lenta, se congela o se queda sin disco | [Recursos de la mini PC](#recursos-de-la-mini-pc) |
| Se gastó voz o faltan tomas de Alex | [Voz y caché](#voz-y-cache) |

## Servicios y Studio

En la mini PC:

```bash
systemctl --user status whatamicraft-studio.service whatamicraft-telegram.service openclaw-gateway.service --no-pager
systemctl --user show whatamicraft-studio.service whatamicraft-telegram.service -p MainPID -p NRestarts -p ActiveState -p WorkingDirectory
loginctl show-user brian -p Linger
journalctl --user -u whatamicraft-studio.service -n 80 --no-pager
journalctl --user -u whatamicraft-telegram.service -n 80 --no-pager
```

Comprobar que Studio responde localmente sin mirar el token:

```bash
ss -ltnp 2>/dev/null | grep 8767 || true
curl -sS --max-time 5 http://127.0.0.1:8767/hello
```

Si responde `/hello` pero no abre desde desarrollo, revisar el túnel de [Abrir Studio](interfaces.md#abrir-studio). Si el servicio está `failed`, `NRestarts` aumenta o el puerto no escucha, leer el final del journal y verificar la ruta del runtime y de las dependencias. No reiniciar todavía si hay un envío en curso; anotar el estado.

## Lenovo no responde

La Lenovo es el nodo de render (`whatamicraft@192.168.0.202`). Un fallo se ve como error de SSH, timeout o render remoto fallido; la producción dirigida **no** hace fallback local (`WAC_RENDER_FALLBACK=0`).

Desde la mini PC, sin mostrar la clave:

```bash
ssh -o ConnectTimeout=5 whatamicraft@192.168.0.202 hostname
```

Si no responde:

1. Confirmar que la Lenovo está encendida, en red y que la IP no cambió.
2. En la mini PC, revisar que `render.env` exista y tenga las variables esperadas sin imprimir la clave; verificar que la clave SSH referenciada exista y tenga permisos privados.
3. Revisar conectividad básica y, si se puede, el estado de SSH en la Lenovo.
4. Buscar en logs de Studio/OpenClaw el error exacto de `remote_render` y si quedó un trabajo a medias en `~/render-jobs/` remoto. No asumir que ese directorio es respaldo.
5. Si la Lenovo vuelve, renderizar solo cuando el operador lo autorice. Un video que no llegó a `pending_review` sigue sin existir para revisión; no se publica nada por un render fallido.

La Lenovo no debe cargar el render pesado en la mini PC como reemplazo improvisado: la mini PC tiene poca memoria y el render local puede afectar servicios. Si se autoriza `--local` o cambiar el fallback, hacerlo con seguimiento de memoria.

## Bot Telegram

Síntoma: el bot no contesta, no llegan pendientes o responde tarde.

- Verificar `whatamicraft-telegram.service` y su journal como arriba.
- Confirmar que `telegram.json` existe con permisos privados y que el bot no está en pausa o bloqueado por otro proceso. **No imprimir el token**: inspeccionar solo nombres de campos o booleanos con un script seguro.
- Revisar que no haya dos instancias del bot ni errores de offset o de red.
- Desde Telegram, `/estado` muestra servicios, automatizaciones, cola y corridas. `/pendientes` solo reenvía ítems en estado `pending`; si un video fue aprobado o rechazado, no reaparece.
- Si un callback falla, el mensaje suele decir el error; no repetir el clic sobre una aprobación o reprogramación sin saber si la operación se aplicó. Consultar primero las colas y `social.sqlite3` en modo solo lectura.

## OpenClaw y automatizaciones

Síntoma: no hay video nuevo a la hora programada o el taller no corre.

- Revisar `openclaw-gateway.service` y sus logs.
- Ver que las tareas `whatamicraft-daily-video` (10:00 ART) y `whatamicraft-creative-lab` (martes y viernes 04:00 ART) existan, estén habilitadas y conserven sus modelos/horarios. La vista Actividad del Estudio lee la base de OpenClaw en modo solo lectura y es la forma más segura de mirar corridas y resultados.
- Distinguir entre **tarea no ejecutada** (gateway, cron, zona horaria, estado de la automatización) y **tarea ejecutada con error** (modelo, timeout, comando de producción, render remoto, `skipped_max_pending`).
- Revisar la cola: si hay `max_pending` videos esperando aprobación, `editorial brief` devuelve `skipped_max_pending` por diseño.
- Recordar que el prompt vivo puede diferir de `deploy/daily-prompt.txt`. No ejecutar `register-crons.sh` como diagnóstico: borra y recrea tareas.

## Publicaciones trabadas

Síntoma: un post no aparece publicado, figura en `review`, quedó en `processing` o hay sospecha de duplicado.

1. Consultar en solo lectura `social.sqlite3` y ver fases, `remote`, `error`, `updated` y `due` por bloque y red (ver [Persistencia](persistencia.md)).
2. Mirar la cuenta social real antes de cualquier acción. Un error de transporte en `uploading`/`finishing`/`processing` puede haber dejado el video publicado aunque la base no tenga confirmación.
3. Revisar el journal de Studio y el estado de pausa (`flags.paused`). Si Studio está pausado, las reservas no se despachan.
4. Si la cuenta expiró (`GrantExpired`), se borró `uid`/`name` y hace falta reconectar/verificar la cuenta en Studio antes de reintentar.
5. Si el post está `review` con error de token/permiso, no insistir con reintentos; corregir la cuenta o los permisos.
6. Si ya está publicado con ID remoto, usar **Vincular** en Studio para pasar a `live` con fecha y URL reales; no reintentar. Si el video se publicó por fuera y no hay fila, también se puede vincular.
7. **TikTok:** revisar la [advertencia de TikTok](publicacion.md#advertencia-sobre-tiktok). La interfaz puede hablar de borrador aunque el envío esté configurado como público (`publishNow: True`, `draft: False`). No aprobar ni reintentar hacia TikTok sin verificar el perfil y el envío en Zernio.

No editar filas de `posts` a mano ni borrar `social.sqlite3` para destrabar. Si se necesita una corrección excepcional, respaldar la base y hacerla con autorización.

## Recursos de la mini PC

```bash
free -h
df -h ~
uptime
systemctl --user --failed --no-pager
journalctl --user -p warning -n 80 --no-pager
```

- **Disco lleno:** suele venir de renders, `lab-renders`, worktrees, videos temporales o backups. No borrar `published/`, `pending_review/`, `pending_scenes/`, `narration/alex/`, `attempts/` ni bases sin respaldo.
- **Memoria:** la mini PC está dimensionada para coordinar, no para renders pesados. Verificar si quedó un proceso local de FFmpeg o Python de render colgado; no matar el trabajador de Studio durante una publicación.
- **Congelamientos o reinicios inesperados:** `deploy/harden-minipc.sh` documenta el ajuste `intel_idle.max_cstate=1` y zram para este hardware, pero no se ejecutó en este relevamiento. Cualquier cambio de arranque o reinicio requiere autorización.
- **Reinicio desde Telegram:** `/reiniciar` pide confirmación y usa un permiso acotado si fue instalado. No usarlo como primera medida de diagnóstico.

## Voz y caché

- Antes de autorizar una síntesis, verificar si existe la toma en `narration/alex/<bloque>/` o en la ruta dirigida correspondiente. Dev y producción pueden usar nombres/metadatos distintos.
- Un fallo de ElevenLabs puede ocurrir por clave vencida, cuota o red; no hay que reintentar en bucle generando renders nuevos. El error se ve en logs y el intento queda fallido o sin voz según el caso.
- No imprimir `narration/elevenlabs.json`. No borrar tomas cacheadas para “limpiar”; son insumo pagado y difícil de reconstruir.
