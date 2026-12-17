# Respaldo y recuperación

La recuperación de WhatAmICraft no es solo código: hay que preservar el inventario, el estado de publicación, la configuración de cuentas, las tareas de OpenClaw y las tomas de voz. **No se probó ninguna restauración durante el relevamiento**; los pasos de esta página son propuestas operativas a validar con autorización.

## Qué respaldar y con qué prioridad

| Prioridad | Dato | Ubicación / observación | Por qué importa |
|---|---|---|---|
| Crítica | Configuración de cuentas y bots | `accounts.json`, `telegram.json`, `narration/elevenlabs.json`, `render.env` | Sin credenciales no se publica, no se verifica ni se sintetiza. Deben guardarse cifradas y separadas de los datos comunes |
| Crítica | Estado de publicación | `social.sqlite3` (con WAL/SHM consistentes) | Contiene reservas, IDs remotos, fases y métricas. Restaurar una copia vieja a ciegas puede duplicar publicaciones |
| Crítica | Inventario y colas | `pending_review/`, `pending_scenes/`, `ready/`, `published/`, `rejected/` | Videos aprobados, pendientes y archivo final |
| Crítica | Configuración viva de OpenClaw | Base/estado del gateway y lista de automatizaciones | El prompt y las tareas registradas no viven solo en Git |
| Alta | Tomas de voz | `narration/alex/` y caché dirigida | Reemplazarlas consume créditos y tiempo |
| Alta | Código y prompts | Git de ambas máquinas más diff de cambios locales, `deploy/daily-prompt.txt`, `editorial.py` | Las dos copias tienen cambios sin confirmar |
| Alta | Datos del taller e historial (dev) | `attempts/`, `fragment-review.sqlite3`, `fragment-library/`, `intro-history.sqlite3`, worktrees | Reanudación y revisión por partes |
| Media | Logs y copias existentes | `backup-daily-*`, journals | Diagnóstico y posible recuperación parcial; verificar integridad antes de confiar |

Los respaldos no deben quedar en el mismo disco ni expuestos en un repositorio o servicio público. Un backup con tokens debe cifrarse y restringirse.

## Respaldo consistente de SQLite

No copiar a mano un `social.sqlite3` que está siendo escrito sin sus archivos WAL. El procedimiento propuesto usa la API de backup de SQLite desde una conexión de solo lectura y escribe un archivo nuevo en un destino elegido:

```bash
python3 - <<'PY'
import sqlite3
from pathlib import Path
src = Path.home() / '.local/share/whatamicraft' / 'social.sqlite3'
dst = Path('/tmp/opencode/whatamicraft-social-backup.sqlite3')  # destino de ejemplo, revisar
dst.parent.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(f'file:{src}?mode=ro', uri=True)
try:
    out = sqlite3.connect(dst)
    with out:
        con.backup(out)
    out.close()
finally:
    con.close()
print(dst, dst.stat().st_size)
PY
```

Esto **escribe el archivo de destino**, aunque no modifica la base de producción. Ejecutarlo solo en una ventana autorizada y verificar que el archivo resultante se pueda abrir con `PRAGMA integrity_check`. Hacer lo mismo con `intro-history.sqlite3`, `fragment-review.sqlite3` (dev) y la base del gateway de OpenClaw si corresponde.

Para el resto del directorio, usar una herramienta de copia que preserve permisos y excluya temporales:
`rsync -a` o `tar` hacia un destino protegido, con una lista explícita. Verificar el espacio libre antes y no copiar `lab-renders/` si no se necesita.

## Restauración propuesta

Nunca restaurar sobre producción sin autorización y sin conservar primero el estado actual. Pasos:

1. **Congelar y evidenciar.** Confirmar que no hay render, envío, corrida de agente ni aprobación en curso. Anotar estado de servicios, rama/commit y diff. Respaldar el estado actual aunque esté dañado: puede contener IDs remotos más nuevos que el backup.
2. **Detener solo lo necesario.** Detener Studio y Telegram de usuario; no tocar el gateway de OpenClaw salvo que se restaure su estado. Evitar que un trabajador reinicie una publicación mientras se reemplaza la base.
3. **Restaurar en un directorio de prueba primero.** Abrir la copia, ejecutar `PRAGMA integrity_check`, revisar conteos por fase y archivos de video referidos. Recién después copiar al directorio de datos con los permisos correspondientes (`0700` en directorios, `0600` en secretos).
4. **Caso `social.sqlite3`:** si el backup es anterior a publicaciones recientes, reconciliar contra las redes sociales reales antes de reactivar. No reenviar reservas que puedan haberse publicado después del backup. Si solo se perdió estado local y las cuentas están sanas, puede ser más seguro vincular a mano las publicaciones confirmadas que restaurar una cola ciega.
5. **Caso archivos de video:** restaurar el trío completo (`.json`, `.png`, `.mp4`) y `review.json`; un trío incompleto no pasa `inventory.validate`. No mezclar un MP4 de un backup con una ficha distinta del catálogo actual.
6. **Caso configuración:** restaurar `telegram.json`/`accounts.json` con permisos privados y verificar tokens solo mediante Studio o las comprobaciones de cuenta, nunca imprimiéndolos. Si se sospecha filtración, rotar credenciales en lugar de reutilizarlas.
7. **Arrancar y verificar de a un servicio.** Primero Studio (puede nacer o quedar pausado; revisar antes de reanudar), luego Telegram. Mirar logs, `/hello`, colas y cuentas. Recién después habilitar publicaciones.
8. **OpenClaw:** si se perdió el gateway, verificar que las automatizaciones sigan registradas o crearlas de nuevo con autorización; recordar que `register-crons.sh` borra y recrea las tareas por nombre. Confirmar horarios, modelos y que no se dispare una corrida no deseada.

## Recuperar código y cambios locales

- Antes de cualquier actualización o rollback, guardar `git diff`, `git diff --cached`, la lista de archivos sin seguimiento y una copia del checkout, incluidos `editorial.py` y `deploy/daily-prompt.txt`.
- Para volver atrás, usar una rama o commit revisado y aplicar un cambio controlado; no hacer `reset --hard` ni `clean` sobre el checkout de producción.
- La copia de la Lenovo se regenera desde la mini PC en cada trabajo y puede contener sobrantes o una versión distinta. No usarla como respaldo del código ni de datos privados.
- Si se perdió el checkout de desarrollo, los datos privados y los videos publicados siguen en la mini PC; no están en Git.

## Recuperar una generación interrumpida

- **Producción:** si el video no llegó a `pending_review`, revisar el pedido `editorial/<id>/` y los logs. Un pedido vence a los 60 minutos y no se puede reutilizar dos veces; no editar `started` para forzar el mismo ID. Un nuevo intento puede reutilizar voz cacheada, pero consume otra ejecución y posiblemente render.
- **Dev:** `attempts/<id>/state.json` conserva la etapa. Un intento interrumpido queda pausado; se puede inspeccionar y continuar con `python3 -m whatamicraft.studio.auto_produce --resume ID` (Operación que puede sintetizar voz o renderizar; requiere autorización). Si el render falló, se repite desde guion y audio guardados; si falló el copy o la entrega, se conserva el render.
- **Revisión por partes (dev):** las notas están atadas al hash del MP4. Si se genera otra versión, las notas anteriores no se trasladan solas y quedan como historial; ver [Historial y fragmentos (dev)](fragmentos.md).
- **Escenas del taller:** si una demo se rechazó, la rama y el worktree pueden seguir en `lab-worktrees/`. Leer `scene.json` y el feedback antes de decidir si se retoma o se descarta.

## Verificación posterior

- Las colas listadas y los conteos de `social.sqlite3` coinciden con lo esperado.
- `/hello` responde y los tres servicios están activos.
- Las cuentas figuran verificadas sin errores de token.
- No hay posts en `review` inesperados ni envíos en curso.
- Las automatizaciones existen, están habilitadas y no hay una corrida disparada por la restauración.
- Se ejecutó una copia de prueba de restauración en un entorno aislado, no solo en producción.
