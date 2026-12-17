# Producción frente a desarrollo

**Evidencia del 17/12/2026.** Se consultaron Git, las unidades de usuario, los procesos, el puerto de Studio, las dos tareas habilitadas, el catálogo y la sonda SSH. No se probó una publicación ni una llamada facturable a Alex. Un archivo en disco no garantiza que un proceso Python de larga vida lo haya recargado.

| Aspecto | Mini PC · producción | Equipo de desarrollo |
|---|---|---|
| Rama y base | `feature/reels07-control` · `2a9af60`, un commit por delante de su referencia remota local | `dev` · `ec245eb` |
| Estado | Cambios locales de motor, Studio, bot y tareas. `editorial.py` y `daily-prompt.txt` sin seguimiento | Refactor amplio, bajas de código, archivos nuevos y documentación sin confirmar |
| Motor | Módulos planos en `whatamicraft/engine/`. El flujo diario usa el quiz; el checkout conserva adaptadores anteriores | Paquetes `data`, `planning`, `script`, `formats`, `visual`, `sound`, `production` y `quality`. Standard es la única vía del generador |
| Pruebas | También hay pruebas junto al paquete | Separadas en `tests/engine` y `tests/studio` |
| Creación diaria | Agente → `editorial` → guion por hechos → voz dirigida → render remoto | Misma intención; pasa por intentos persistentes y plan de render |
| Caché de voz | Nombres de archivo heredados, metadatos con `directed` y directorio por guion en la ruta dirigida | `standard-timed.wav`, `standard-cues.json` y, al reanudar, `plan.json` más `alex.wav` |
| Trabajo intermedio | `TemporaryDirectory` para la salida de producción. Se conserva el pedido editorial, no todos los pasos | `attempts/<id>` y puntos de control. No es una migración de los temporales previos |
| Revisión | Video completo, escenas, aprobación en Telegram | Agrega revisión por tramo, historial, biblioteca y comprobaciones de revisión |
| Catálogo | 66 fichas cargadas | 66 fichas cargadas. Igual cantidad no prueba igualdad de texto, reglas o esquema |

## Incompatibilidades que importan

- El Studio que valida inventario compara la ficha renderizada con el catálogo. Renombrar un campo o cambiar reglas puede invalidar un MP4 sano. No regeneres ni migres los publicados en bloque.
- El cliente de render debe enviar opciones que entienda el motor copiado a la Lenovo. Un archivo de guion nuevo con código viejo puede terminar en voz y pistas incompatibles.
- La tarea activa vive en OpenClaw. Cambiar `deploy/daily-prompt.txt` o `register-crons.sh` en Git no actualiza por sí mismo el trabajo registrado. La recíproca también vale.
- La versión del paquete en `pyproject.toml` no incluye el estado del directorio de trabajo, del banco de audio ni de los prompts.

## Cómo repetir el relevamiento

Ejecutá por separado en cada checkout. El resultado de `status` incluye los archivos nuevos; un diff vacío no alcanza.

```bash
git branch --show-current
git rev-parse HEAD
git status --short --untracked-files=all
git diff --stat
git diff --cached --stat
```

Para distinguir el archivo editado del servicio cargado, compará `WorkingDirectory`, `ExecMainStartTimestamp` y la fecha de los módulos modificados. Ver [comprobaciones](incidentes.md). Antes de proponer una unificación, leé [riesgos y prioridades](estabilidad.md).
