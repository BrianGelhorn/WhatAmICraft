# Revisión y publicación

**Aprobar es una decisión humana.** Ni el carril diario ni el taller publican; solo pasan candidatos a revisión. La aprobación desde Telegram o la programación explícita desde Studio crean reservas por red en `social.sqlite3`, que el trabajador de Studio despacha una por una.

## Configuración observada en producción

`telegram.json` en la mini PC tenía, al corte:

| Campo | Valor |
|---|---|
| `slot_time` | `19:30` |
| `auto_schedule` | `true` |
| `max_pending` | `3` |
| `networks` | `instagram`, `facebook`, `youtube`, `tiktok` |

Además, en `social.sqlite3` el flag `paused` estaba en `0`: la publicación automática no estaba pausada. `max_pending` limita cuántos videos pueden esperar aprobación; no limita cuántos posts puede tener una cuenta. `auto_schedule` decide si aprobar en Telegram programa de inmediato las redes disponibles o solo mueve el video a `ready/`.

## Aprobar, guardar, rechazar o regenerar

- **Aprobar y programar (Telegram):** mueve `pending_review/<bloque>/` a `ready/<bloque>/` y, si `auto_schedule` está activo, busca el siguiente horario libre a la hora `slot_time` en `America/Argentina/Buenos_Aires`. Programa todas las redes configuradas que tengan cuenta verificada (`uid`), configuración completa y sin publicación previa para ese bloque. Exige confirmación de inbox para TikTok en la validación del formulario.
- **Guardar en inventario:** mueve el bloque a `ready/` sin programar. La nota indica que queda para programación manual.
- **Rechazar:** mueve el pendiente a `rejected/<bloque>[-timestamp]/` con `rejection.json`; el bot permite agregar un motivo corto como feedback después del rechazo.
- **Pedir cambios o regenerar:** marca el pendiente como `regenerate_requested`; no publica. El bot puede lanzar una corrida de agente con el feedback del operador.
- **Revisión por partes (dev):** agrega notas por tramo y revisión por hash; ver [Historial y fragmentos (dev)](fragmentos.md).

La aprobación usa el hash SHA-256 de la versión mostrada: si el archivo cambió entre el envío del mensaje y el clic, la operación se rechaza para no aprobar otra versión.

## Horarios y reservas

- `next_publish_slot` toma el próximo `HH:MM` diario en horario argentino que no choque con otra reserva existente. El formulario de Studio también rechaza dos bloques en el mismo minuto.
- Cada fila de `posts` identifica `(key, net)` como clave primaria. Existe un índice único por `(net, remote)` cuando hay ID remoto, para evitar registrar dos veces el mismo video remoto.
- Programar congela el copy adaptado por red y, antes de la entrega, la creatividad elegida (intro, portada, etc.). Si la edición del video cambió, hay que mirar la vista previa de nuevo antes de programar.
- El trabajador marca `heartbeat` y procesa primero reservas vencidas y luego confirmaciones pendientes. Si Studio arranca una base nueva o sin flag de pausa, nace **pausado** por diseño; hay que reanudar explícitamente desde Studio o `/reanudar`.

## Estados de una publicación

| Fase | Significado |
|---|---|
| `queued` | Reserva programada esperando hora o turno del trabajador |
| `sending` | El trabajador tomó la reserva y está validando cuenta, permisos y media |
| `uploading` | Subida iniciada; se guarda el ID remoto o contenedor cuando existe |
| `finishing` | Cierre de subida o preparación de publicación |
| `processing` | La red está procesando el video; se consulta el estado |
| `container` | Instagram creó un contenedor y espera `FINISHED` para publicar |
| `inbox` | Estado devuelto por el flujo TikTok/Zernio cuando el ID remoto es de bandeja y no de publicación |
| `live` | La red confirmó la publicación; se guarda `published` y el ID remoto |
| `review` | Error, permiso vencido, resultado desconocido o acción manual requerida; requiere revisar antes de tocar |

Un video pasa a `published/` cuando **todas** las filas de sus redes están en `live` y se ejecuta el archivado. Si una red queda en `review`, el bloque sigue en `ready/` para no perder el estado de las demás.

## Comportamiento por red

| Red | Cómo publica | Notas de verificación |
|---|---|---|
| **YouTube** | Subida reanudable a la API de YouTube con `privacyStatus: public`; luego consulta `videos.status` | Al quedar `live` intenta fijar la miniatura. Si la cuenta no confirma permisos de lectura/métricas, `check_publishing` lo detecta antes de subir |
| **Facebook** | Inicia `video_reels`, sube el MP4 y cierra con `video_state=PUBLISHED`; luego consulta estado | Si Facebook rechaza el video o expira, pasa a `review`. Fija miniatura al finalizar |
| **Instagram** | Crea contenedor de Reels, sube o indica URL pública HTTPS según el modo de cuenta, espera `FINISHED` y llama a `media_publish` | Requiere cuenta profesional y permisos de publicación, lectura y métricas. El ID puede ser contenedor antes de ser post |
| **TikTok** | Usa Zernio para subir media y crear el post; consulta el estado del envío | **Discrepancia abierta:** ver abajo |

### Advertencia sobre TikTok

El código y los textos observados no coinciden:

- Studio exige confirmar “el envío del borrador a TikTok” y el flujo de Zernio puede devolver un ID de bandeja (`v_inbox…`) que deja el post en `inbox`, con acción específica `reset_inbox` para limpiar un borrador sin publicar ni métricas.
- Sin embargo, `send_tiktok_draft` observado en dev y producción arma las opciones con `draft: False`, `privacyLevel: PUBLIC_TO_EVERYONE`, `publishNow: True` y confirma reproducción/consentimiento expreso antes de crear el post.

**No se probó contra TikTok ni Zernio durante el relevamiento.** Hasta resolverlo, tratar cualquier aprobación con TikTok como una posible publicación pública inmediata, no como borrador.

## Reintentos, vinculación y retiro

- **Cancelar:** solo borra una fila `queued`. No cancela una subida ya iniciada.
- **Reintentar automáticamente:** ante errores de transporte (DNS, desconexión, timeout o servicio temporalmente caído) en la verificación previa a subir, Studio espera 1, 3, 5, 10 y 15 minutos entre intentos. Conserva el horario original y la cuenta. No programa reintentos fuera de la primera hora ni para otra fecha argentina. La pausa general sigue teniendo prioridad.
- **Con ID remoto:** si falla la consulta de estado, solo vuelve a consultar el mismo ID. Nunca reinicia la subida automáticamente. Si pudo haberse enviado un pedido de publicación sin respuesta, cambió la cuenta, venció un permiso o se agotaron los intentos, pasa a revisión.
- **Telegram:** el bot informa el primer fallo y si hace falta intervención. Si no hay conexión, queda un aviso persistente por bloque y red con la última incidencia. Se retira al confirmar el envío del aviso. La tabla `publication_retry` conserva los reintentos y `publication_alert` los avisos pendientes en `social.sqlite3`.
- **Reintentar manualmente:** solo desde `review`, con confirmación `checked` y la misma cuenta original (`uid`). Vuelve a `queued` con hora actual; si el video estuvo más de una hora vencido, primero hay que verificar el destino.
- **Vincular manualmente:** permite pasar a `live` un post que ya se publicó por fuera o cuyo ID no se confirmó. Si ya estaba `live` con otro ID remoto, exige mantenerlo. Admite `published`, `remote`, URL y métricas manuales.
- **Retirar bloque:** solo si todas las redes están `live`; mueve el bloque de `ready/` a `published/`. No borra videos ni publicaciones.
- **Resetear inbox (TikTok):** solo para un post `inbox` sin publicación ni métricas y con el ID remoto exacto; no es un reintento de publicación.

## Métricas y conciliación

El trabajador actualiza métricas de posts `live` cada hora durante las primeras ~76 horas y después cada 24 horas, procesando hasta cuatro por ciclo; la sincronización manual desde Studio recorre todos los posts. Guarda muestras en `samples` con fuente `api` o `manual`. Las etiquetas de experimento (`hook`, `difficulty`, `ending`, `format`) se guardan en `flags` por bloque.

Al arrancar, una fila que haya quedado en una fase intermedia se marca para revisar: el proceso pudo haberse interrumpido después de hablar con la red y antes de guardar la confirmación. La regla segura es **mirar primero la cuenta real**; después vincular, reintentar o dejar registrado el resultado.
