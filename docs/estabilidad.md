# Riesgos y prioridades

Este orden no sale de una métrica automática ni de una caída observada: resume **riesgos estructurales** visibles en el código y en la configuración del 17/12/2026. Un riesgo alto significa que un cambio común puede producir un video incorrecto, una publicación duplicada o una pérdida difícil de reconstruir.

!!! note "Alcance"
    No se ejecutaron renders, publicaciones, llamadas a proveedores, reinicios ni pruebas durante el relevamiento. Las prioridades marcadas como **Propuesta** son decisiones sugeridas, todavía no implementadas.

## Riesgos priorizados

| Prioridad | Riesgo | Evidencia observada | Mitigación actual / límite |
|---|---|---|---|
| Alta | **Dos árboles divergentes y editados a mano** | Dev está en `dev` (`ec245eb`) con un refactor amplio sin confirmar. Producción está en `feature/reels07-control` (`2a9af60`) con cambios locales y archivos sin seguimiento (`editorial.py`, `daily-prompt.txt`). | Git no es la fuente efectiva de lo que corre. Un `pull` o una fusión a ciegas puede romper el contrato de render o invalidar fichas ya publicadas. |
| Alta | **La configuración viva de OpenClaw no está en Git** | Las tareas `whatamicraft-daily-video` y `whatamicraft-creative-lab` están registradas dentro de OpenClaw. El prompt diario también existe como archivo en `deploy/daily-prompt.txt`. | Editar el archivo no actualiza la tarea registrada; volver a ejecutar `deploy/register-crons.sh` borra y recrea ambas tareas. Los modelos, horarios y prompts pueden diferir del repositorio. |
| Alta | **Un solo nodo de render y una copia compartida con borrado** | La mini PC delega en la Lenovo (`whatamicraft@192.168.0.202`, 6 workers, timeout 600 s, fallback local desactivado). `remote_render.py` sincroniza `whatamicraft/` y `deploy/` con borrado de archivos sobrantes sobre un repositorio principal compartido. | Si SSH falla, la producción dirigida no renderiza. Dos trabajos con versiones distintas pueden pisarse en la Lenovo. La copia remota no es respaldo ni fuente de verdad. |
| Alta | **TikTok: el texto de la interfaz y el envío real no coinciden** | El flujo de Studio/Telegram habla de borrador y pide confirmación de bandeja (`inbox`). En cambio, `send_tiktok_draft` observado en dev y producción envía `draft: False`, `privacyLevel: PUBLIC_TO_EVERYONE` y `publishNow: True`. | No se probó contra TikTok/Zernio. Hasta revisarlo y corregirlo, **no asumir que TikTok queda como borrador privado**. Es el punto más urgente antes de aprobar envíos a esa red. |
| Alta | **Publicaciones sin confirmación no siempre son reintentables** | Un error de transporte durante `uploading`, `finishing` o `processing` deja el post en `review` con advertencia de envío sin confirmar. La red puede haber recibido el archivo. | El reintento exige verificar cuenta y destino, pero el operador debe comprobar el perfil real antes de reintentar. La base no puede saber sola si el video quedó publicado. |
| Media | **El catálogo es contrato de validación, no solo datos** | `inventory.validate` compara la ficha renderizada con la ficha actual del catálogo y exige `edition == 10` y formato Standard. | Editar una ficha, un campo o una regla puede invalidar un MP4 sano en `ready/`. No hay migración automática de pendientes ni publicados. |
| Media | **Dos procesos escriben el mismo estado** | Studio y el bot Telegram son servicios separados. Comparten `social.sqlite3`, `telegram.json`, colas en disco, `state.json` y bloqueos de archivo. | Hay WAL y bloqueos `flock`, pero no hay una API única ni transacciones que abarquen archivos y base. Evitar ediciones manuales y acciones simultáneas sobre el mismo bloque. |
| Media | **La voz tiene costo y caché con formatos heredados** | `voice_synth` consulta la caché antes de sintetizar; puede llamar a ElevenLabs si `allow_tts` está activo. Dev y producción usan nombres y metadatos de caché diferentes para tomas dirigidas. | No borrar `narration/alex/` sin respaldo. Un cambio de código de voz puede volver a pedir créditos o dejar tomas huérfanas. |
| Media | **Los respaldos existen, pero no hay restauración verificada** | Se observaron directorios `backup-daily-*` en datos y copias de configuración de Telegram. No se probó restaurar ninguno ni se verificó su cobertura completa. | Un respaldo no comprobado no demuestra recuperación. Ver [Respaldo y recuperación](recuperacion.md). |
| Media | **Dependencias privadas y equipo de poca memoria** | La mini PC usa un runtime descomprimido en `~/.local/opt/whatamicraft` y el perfil de `runtime.sh`. La Lenovo concentra el render pesado. | Reinstalar paquetes del sistema o forzar render local puede romper el entorno o agotar RAM. |
| Baja | **Privacidad de configuración y logs** | La documentación, las rutas, las IP privadas y los archivos de credenciales viven en el mismo entorno de operación. | No publicar este manual ni pegar tokens, `accounts.json`, `telegram.json` o `render.env` en mensajes o tickets. |

## Decisiones que conviene tomar antes de tocar producción

**Propuesta, no implementada:**

1. **Definir una fuente de verdad.** Elegir si el próximo corte sale de un commit limpio de `dev` o de una rama de integración creada desde producción, con revisión explícita de los cambios locales de ambas máquinas. No hacer merge directo entre los dos árboles.
2. **Congelar una foto del estado actual.** Registrar los hashes de código, catálogo, prompts, configuración de OpenClaw y bases de datos antes de cualquier cambio. Usar [Comprobaciones](versiones.md#como-repetir-el-relevamiento) y [Respaldo](recuperacion.md).
3. **Aislar la configuración de OpenClaw.** Versionar los prompts y tratar el alta de tareas como un despliegue con revisión. No ejecutar `register-crons.sh` sin autorización: elimina y vuelve a crear los trabajos.
4. **Cerrar el contrato de TikTok.** Revisar el código de publicación y la documentación de Zernio/TikTok; decidir si el comportamiento correcto es borrador o publicación directa y alinear texto, estados y pruebas.
5. **Escribir pruebas de contrato para el borde peligroso.** Validación de ficha/catálogo, sincronización remota, estados de publicación y discrepancia de TikTok. Las pruebas unitarias no cubren las credenciales reales ni la red.
6. **Probar una restauración completa en un entorno aislado.** Definir qué se pierde aceptablemente (por ejemplo, métricas recientes) y qué es irremplazable (videos publicados, tomas de voz, configuración de cuentas).

## Qué no hacer

- No interpretar “servicio activo” como “flujo sano”: Studio y el bot pueden estar activos aunque OpenClaw, SSH o una red fallen.
- No regenerar ni mover en bloque `published/` o `ready/` para “normalizar” el catálogo.
- No reintentar un post en `review` sin revisar primero la red social.
- No borrar `attempts/`, `pending_review/`, `pending_scenes/`, `narration/alex/` ni `fragment-library/` para liberar espacio sin autorización y respaldo.
- No actualizar código ni configuración de producción durante una corrida diaria o un envío en curso.
