# Archivos y bases de datos

El estado operativo vive fuera del repositorio en `~/.local/share/whatamicraft` de la mini PC (configurable con `WAC_DATA`). Los archivos de configuración y credenciales están en el mismo árbol de datos y no se versionan. El código en Git no reconstruye por sí solo la cola, las métricas, las tomas de voz ni las cuentas sociales.

## Directorios y archivos observados

| Ruta bajo el directorio de datos | Qué contiene | Notas |
|---|---|---|
| `pending_review/<bloque>/` | Trío renderizado, `review.json`, `copy.json`, `contact-sheet.png`, `thumbnails/` | Candidatos esperando aprobación humana |
| `pending_scenes/<slug>/` | `demo.mp4`, `scene.json` | Demos de escenas, pistas o intros del taller; incluye `tests_ok`, rama, worktree y feedback |
| `ready/<bloque>/` | Trío aprobado | Inventario listo para publicar; puede quedarse si alguna red falla |
| `published/<bloque>/` | Trío archivado | Se mueve al quedar todas las redes `live` |
| `rejected/<bloque>[-timestamp]/` | Trío rechazado y `rejection.json` | Papelera operativa; no borrar sin respaldo |
| `incoming/` | Transferencias temporales de inventario | Directorio de trabajo con lock de inventario |
| `editorial/<id>/` | `brief.json`, `script.json`, `started`, `lock` | Pedidos del carril diario; el pedido vence a los 60 min |
| `attempts/<id>/` | `state.json`, guion, voz, renders y puntos de control | **Dev**; historial persistente por intento |
| `attempts/` | Estado de intentos | Si no hay archivos recuperables de versiones viejas, no reanudables |
| `narration/alex/` | Tomas WAV y metadatos de voz por bloque/ruta dirigida | Caché costosa de reemplazar; no borrar sin backup |
| `narration/elevenlabs.json` | Configuración de voz de ElevenLabs | Secreto; permisos privados |
| `intro-history.sqlite3` | Decisiones de recetas de intro (`picks`, `forced`) | Lo usa `intro_lab` |
| `fragment-review.sqlite3` | Notas por bloque, revisión/hash, tramo, origen, estado | **Dev**; cola de feedback por partes |
| `fragment-library/` | `versions/<bloque>/<sha>.json` y `sources/<hash>.zip` | **Dev**; manifiestos y fuentes archivadas por hash |
| `social.sqlite3` (+ `-wal`, `-shm`) | Cuentas, posts, muestras de métricas y flags | Estado de publicación y métricas |
| `telegram.json` | Token del bot, chat, `slot_time`, `auto_schedule`, `max_pending`, `networks` | Secreto; las escrituras guardan backup `telegram-previous-*` |
| `accounts.json` | Credenciales y configuración de redes sociales | Secreto |
| `state.json` y `lock` | Estado del inventario clásico y bloqueo de reserva | No editar a mano |
| `backup-daily-*` | Copias diarias observadas | No se verificó su contenido ni restauración |
| `lab-worktrees/`, `lab-renders/`, `lab-output/` | Worktrees, renders y salidas del taller | Persistentes; pueden ocupar espacio |
| `alex/`, `whatamicraft/` | Directorios de datos observados en la raíz | Revisar antes de asumir su contenido; no borrar a ciegas |

El bot guarda su propio estado en `telegram-state.json` (offset de actualizaciones, mensajes enviados, feedback pendiente y salud de servicios), protegido por `.telegram-state.lock` y `.telegram-send.lock`. Existen además configuraciones de los modos Desktop/voice-only; confirmar en el código antes de moverlas.

## `social.sqlite3`

La base se abre en modo WAL y se comparte entre Studio y el bot; el trabajador de Studio es el que despacha publicaciones y métricas. Esquema observado:

- `accounts(net PRIMARY KEY, uid, name, checked, error)`: cuenta verificada por red.
- `posts(key, net, phase, remote, due, published, updated, title, caption, uid, error, own, link, last_fetch)`: una fila por bloque y red, clave primaria `(key, net)`. Índice único en `(net, remote)` cuando `remote != ''`.
- `samples(key, net, stamp, source, metrics)`: muestras JSON de métricas, fuente `api` o `manual`.
- `flags(name PRIMARY KEY, value)`: pausa, heartbeat, error, estado de sincronización, edición/portada/creatividad elegida, experimentos y tokens de sincronización.

## Concurrencia y escritura

- **`social.sqlite3`:** WAL y transacciones para reservas; el trabajador y los endpoints usan un lock en memoria dentro de Studio. Entre procesos distintos, el bot puede leer/escribir flags y reservas a través de su propia instancia de `Studio`; no hay coordinación global más allá de la base.
- **Colas de revisión:** `review_queue` toma un `flock` por bloque (`pending_review/.<bloque>.lock`) y usa reemplazo atómico de `review.json`. `stage_video` escribe en un temporal y lo mueve al final. `fragment_review` usa transacciones `BEGIN IMMEDIATE`.
- **Inventario:** `inventory.py` usa `lock` con `flock` y reemplazo atómico de `state.json`; las transferencias escriben primero en `incoming/` y renombran al aceptar.
- **Intentos (dev):** `attempts.py` usa `state.tmp` y reemplazo atómico más bloqueo por intento.
- **Regla práctica:** no editar JSON ni SQLite “en caliente” desde otra terminal. Para consultar, abrir en solo lectura; para cambiar estado, usar Studio, Telegram o las funciones del código.

## Consultas de solo lectura

En la mini PC, sin `sqlite3` instalado necesariamente, se puede usar Python en modo read-only. Este ejemplo no modifica ni bloquea la base:

```bash
python3 - <<'PY'
import sqlite3
from pathlib import Path
p = Path.home() / '.local/share/whatamicraft' / 'social.sqlite3'
con = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
print('posts por fase:', con.execute(
    'SELECT phase, COUNT(*) FROM posts GROUP BY phase ORDER BY phase').fetchall())
print('pausa:', con.execute(
    "SELECT value FROM flags WHERE name='paused'").fetchone())
print('cuentas:', con.execute(
    'SELECT net, uid, name, error FROM accounts ORDER BY net').fetchall())
con.close()
PY
```

Para revisar colas en disco:

```bash
python3 - <<'PY'
from pathlib import Path
d = Path.home() / '.local/share/whatamicraft'
for name in ('pending_review', 'pending_scenes', 'ready', 'published', 'rejected'):
    p = d / name
    print(name, sorted(x.name for x in p.iterdir() if x.is_dir() and not x.name.startswith('.')) if p.is_dir() else [])
PY
```

No imprimir `accounts.json`, `telegram.json`, `narration/elevenlabs.json` ni valores de `flags` que contengan creatividades o tokens. Los reportes de incidentes deben usar solo conteos, IDs de bloque y estados.
