# Instalación y despliegue

!!! warning "Procedimiento sensible"
    Nada de esta sección se ejecutó durante el relevamiento. Desplegar, reiniciar servicios o re-registrar tareas cambia el sistema en producción y requiere autorización explícita. Los dos checkouts tienen cambios locales; no hacer `pull`, `merge` ni `reset` a ciegas.

## Estado observado

- **Mini PC (`brian@192.168.0.106`):** checkout `/home/brian/WhatAmICraft`. Los cambios locales que estaban sin confirmar se respaldaron en `~/whatamicraft-local-backup-20261217.tar.gz`, se integraron en `pre-main` (incluida la actuación de hielo) y el checkout quedó limpio para el deploy automático. Datos en `~/.local/share/whatamicraft`; runtime privado en `~/.local/opt/whatamicraft/runtime`; configuración de render en `~/.config/whatamicraft/render.env`.
- **Servicios de usuario:** `openclaw-gateway.service`, `whatamicraft-studio.service` y `whatamicraft-telegram.service` activos. Studio escucha solo en `127.0.0.1:8767`.
- **Render remoto:** `WAC_RENDER_HOST=whatamicraft@192.168.0.202`, `WAC_RENDER_REPO=WhatAmICraft`, `WAC_RENDER_WORKERS=6`, `WAC_RENDER_TIMEOUT=600`, `WAC_RENDER_FALLBACK=0`, con clave SSH configurada.
- **OpenClaw:** dos automatizaciones habilitadas (`whatamicraft-daily-video` y `whatamicraft-creative-lab`) creadas fuera de Git.
- **Desarrollo:** `/home/brian/Documents/WhatAmICraft`, rama `dev` con el refactor, la revisión editorial y la documentación.

## Deploy automático desde `main`

**Activo al 17/12/2026.** El workflow `.github/workflows/deploy-production.yml` se dispara con `push` a `main` (o `workflow_dispatch` sobre `main`) y ejecuta `deploy/deploy-production.sh` en el runner self-hosted de la mini PC (`[self-hosted, linux, x64]`).

El script:

1. Rechaza el deploy si el checkout de producción tiene cambios locales sin resolver; no usa `reset --hard` ni `clean`.
2. Hace `fetch` de `origin main` y se posiciona en el commit verificado de `main` (`DEPLOY_SHA`).
3. Verifica que el runtime privado pueda importar Cairo y NumPy.
4. Actualiza las unidades de usuario de Studio y Telegram, y reinicia primero Studio; espera a que `/hello` responda en `127.0.0.1:8767`.
5. Reinicia después Telegram y verifica que quede activo.
6. Si algo falla, vuelve al commit anterior y reinicia los servicios con ese código. Si todo sale bien, guarda el SHA desplegado en `~/.local/share/whatamicraft/deploy-state/release-version`.

El deploy **no** toca `~/.local/share/whatamicraft`, `~/.config/whatamicraft`, secretos, tareas de OpenClaw ni la Lenovo. La Lenovo recibe el código cuando la mini PC inicia el siguiente render remoto, porque `remote_render.py` sincroniza `whatamicraft/` y `deploy/` por `rsync`.

El workflow requiere que el runner self-hosted `MiniPc` esté registrado y activo en GitHub. Al 17/12/2026 se volvió a registrar como `MiniPc` con las etiquetas `self-hosted, linux, x64, mini-pc` y quedó online como unidad transitoria de usuario `whatamicraft-actions-runner`. La unidad de sistema existente sigue habilitada para el arranque, pero estaba inactiva y no se pudo iniciar sin `sudo`; para dejarla como servicio permanente hay que ejecutar `sudo systemctl restart actions.runner.BrianGelhorn-WhatAmICraft.MiniPc.service`.

El stack Python reemplazó al stack Node/Remotion anterior en `main`; a partir de esa promoción, cada push a `main` dispara el deploy. El script rechaza el deploy si el checkout `/home/brian/WhatAmICraft` conserva cambios locales sin reconciliar; por eso los cambios locales se respaldaron y se limpiaron antes de promover.

## Piezas de una instalación

### 1. Runtime privado

`deploy/deps.sh` verifica e instala en `~/.local/opt/whatamicraft/runtime` los paquetes necesarios para NumPy, Cairo, FFmpeg/ffprobe, Lato y fontconfig sin ejecutar scripts de mantenimiento del sistema. `deploy/runtime.sh` arma `LD_LIBRARY_PATH`, `PYTHONPATH`, `PATH` y `FONTCONFIG_FILE`, fija `OPENBLAS_NUM_THREADS=1` y `OMP_NUM_THREADS=1`, y carga las variables `WAC_RENDER_*` de `render.env` solo si todavía no están definidas.

No reemplazar este runtime por instalaciones globales sin revisar cómo lo usan las unidades y la CLI. Un cambio de runtime puede romper tanto el render local como la verificación de inventario.

### 2. Unidades de usuario

`deploy/whatamicraft-studio.service` y `whatamicraft-telegram.service` son unidades de usuario (`~/.config/systemd/user`), con `WorkingDirectory`, `PYTHONPATH`, `Restart=on-failure`, `RestartSec=5` y `Nice=5`. Usan `deploy/runtime.sh` para ejecutar Python.

`deploy/install-minipc.sh` instala o actualiza esas unidades, habilita y **reinicia** ambos servicios. No se ejecutó en este relevamiento. Para que los servicios de usuario sobrevivan sin sesión iniciada, verificar el lingering:

```bash
loginctl show-user brian -p Linger
```

El gateway de OpenClaw es un servicio aparte ya existente. No crear un segundo gateway ni reemplazar sus unidades desde este proyecto.

### 3. Variables de render remoto

`~/.config/whatamicraft/render.env` contiene configuración privada; no versionarla ni mostrarla completa. Campos interpretados por `remote_render.py` y `runtime.sh`:

- `WAC_RENDER_HOST`: destino SSH, por ejemplo `whatamicraft@192.168.0.202`.
- `WAC_RENDER_SSH_KEY`: ruta de la clave privada.
- `WAC_RENDER_REPO`: ruta relativa o nombre del repositorio en el nodo remoto.
- `WAC_RENDER_WORKERS`: cantidad de procesos de render.
- `WAC_RENDER_TIMEOUT`: límite en segundos.
- `WAC_RENDER_FALLBACK`: si permite render local cuando falla el remoto; en producción observado `0`.

El nodo remoto necesita el mismo Python/FFmpeg/Cairo/NumPy, acceso SSH y el checkout de trabajo. `remote_render.py` sincroniza `whatamicraft/` y `deploy/` con borrado de sobrantes, y los insumos de voz, banco e intros. No tratar el checkout remoto como fuente de verdad ni como respaldo.

### 4. OpenClaw

Las tareas se registran con `deploy/register-crons.sh`. El script:

- usa el binario de OpenClaw del gateway existente;
- elimina por nombre las tareas previas `whatamicraft-daily-video` y `whatamicraft-creative-lab`;
- vuelve a crearlas con los prompts, horarios, modelos y timeouts definidos en el mismo archivo y en `deploy/daily-prompt.txt`.

**No ejecutarlo sin autorización:** reemplaza las tareas vivas y puede perder ajustes hechos directamente en OpenClaw. El script es la receta de alta, no la prueba de lo que está corriendo.

## Procedimiento propuesto para un cambio

No implementado; sirve como lista de control para una intervención autorizada.

1. **Capturar estado y respaldo.** Anotar rama, commit, cambios locales y archivos sin seguimiento en ambas máquinas; respaldar datos y configuración según [Respaldo y recuperación](recuperacion.md). Confirmar que no hay render, envío ni corrida de agente en curso.
2. **Preparar el cambio fuera de producción.** Partir de una rama o worktree revisado, con pruebas y auditoría de arquitectura en verde. Si se integran cambios de dev, revisar explícitamente compatibilidad de fichas, catálogo, opciones de render y esquema de datos.
3. **Actualizar código de forma controlada.** Llevar el cambio al checkout de producción sin descartar cambios locales existentes: confirmarlos, moverlos a una rama o aplicar un parche revisado. No usar `git reset --hard` ni `git clean` en producción.
4. **Actualizar dependencias solo si hace falta.** Si cambió el runtime, ejecutar `deps.sh` con autorización y verificar las dependencias antes de reiniciar servicios.
5. **Reiniciar un servicio por vez.** Primero Studio, luego Telegram, o según el cambio; verificar `is-active`, el puerto local y los logs. El gateway de OpenClaw solo se reinicia si el cambio lo requiere.
6. **Actualizar OpenClaw si cambió su contrato.** Editar el prompt/registro y volver a registrar las tareas de forma consciente. Confirmar horarios, modelos y que sigan habilitadas.
7. **Verificar sin disparar publicaciones.** Abrir Studio, comprobar `/hello`, revisar colas y estado de cuentas/proveedores en modo lectura. No generar un video real ni enviar a redes como prueba salvo autorización.
8. **Observar la próxima corrida.** Revisar logs y resultado antes de dar el despliegue por bueno. Si algo falla, no reintentar publicaciones “a ciegas”: ver [Revisión y publicación](publicacion.md).

## Riesgos específicos del despliegue

- Subir código nuevo a la mini PC sin actualizar el contrato puede hacer que el render remoto sincronice un motor incompatible a la Lenovo.
- Actualizar solo la Lenovo y no la mini PC deja dos versiones distintas entre cliente y ejecutor.
- Cambiar el catálogo puede hacer fallar `inventory.validate` sobre videos ya pendientes en `ready/`.
- Ejecutar `install-minipc.sh` reinicia los servicios; hacerlo durante una subida puede dejar posts en `review`.
- `register-crons.sh` no es idempotente en sentido estricto: borra y recrea trabajos.
- Las unidades usan `Restart=on-failure`: un proceso que muere por configuración quedará reiniciándose sin necesariamente resolver el problema.
