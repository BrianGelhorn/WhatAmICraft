# Studio, Telegram y API

Hay tres interfaz de operación: el Estudio web local, el bot de Telegram y las vistas de Actividad/Arquitectura. Todas leen el mismo directorio de datos privado; ninguna es un servicio público.

## Abrir Studio

Studio escucha solo en loopback (`127.0.0.1:8767`). Al hostear el dashboard en local incluye el manual compilado en `http://127.0.0.1:8767/docs/` (requiere `mkdocs build`) y un enlace **Manual** en la barra de navegación. No hace falta abrir el puerto en la LAN ni publicarlo. Desde el equipo de desarrollo se accede con un túnel SSH:

```bash
ssh -L 8767:127.0.0.1:8767 brian@192.168.0.106
```

Después abrí en el navegador local `http://127.0.0.1:8767`. El token local de Studio se puede consultar en la mini PC con:

```bash
PYTHONPATH=$HOME/WhatAmICraft bash $HOME/WhatAmICraft/deploy/runtime.sh \
  /usr/bin/python3 -m whatamicraft.studio.server token
```

No pegues ese token en mensajes, capturas ni issues. Studio inyecta el token en la página servida y exige la cabecera `X-Studio` en sus endpoints de API; además valida el origen `http://127.0.0.1:8767`, `Content-Type: application/json` y que la petición venga de loopback. El endpoint `/hello` devuelve el hash del token para comprobar que el servicio responde sin revelarlo.

## Secciones de Studio

| Ruta | Sección | Función principal |
|---|---|---|
| `/` | Inicio | Estado general, inventario y accesos |
| `/metricas` | Métricas | Últimos datos, experimentos y sincronización manual de métricas |
| `/publicaciones` | Publicaciones | Revisión de videos, programación, calendario, cuentas por red, portada, edición, enlaces, reintentos y retiro |
| `/cuentas` | Cuentas | Verificación y conexión de cuentas sociales y configuración de narración/Telegram según la vista local |
| `/actividad` | Actividad | Servicios, memoria/disco, colas, corridas de OpenClaw y logs con redacción |
| `/arquitectura` | Arquitectura | Mapa de módulos, auditoría estática, simulación/probar videos por capa |
| `/plan` | Plan | Roadmap de piezas reutilizables y métricas reales del motor |

Las acciones de API se agrupan en:

- **Métricas:** `sync`, `latest`, `experiment`.
- **Publicaciones:** `schedule`, `pause`, `cancel`, `retry`, `link`, `retire`, `reset_inbox`, `edition`, `thumbnail`.
- **Cuentas:** `probe`, `connect`, `recent`.

En dev existen además `/api/attempts` y `/api/fragments` para historial de intentos y revisión por partes. No se observaron esas pantallas en el servicio activo de producción; no asumir que están desplegadas.

### Vistas de diagnóstico

- **Actividad:** consulta servicios de usuario, uso de memoria y disco, colas de revisión, ejecuciones de OpenClaw y logs recientes. Redacta tokens y claves antes de mostrarlos; aun así, tratar la vista como información privada. Es de solo lectura salvo las acciones normales de Studio.
- **Arquitectura:** ejecuta `architecture.py` sin importar el motor ni leer configuración de usuario. Muestra módulos, dependencias, ciclos conocidos del baseline y hallazgos nuevos. Las acciones “probar”, “simular” y “videos” pueden lanzar una simulación aislada o un render de prueba; no usarlas en producción sin autorización.
- **Plan:** lee `roadmap.json` y calcula métricas en vivo (fichas, acciones, cobertura de remates, cruces a Cairo, hallazgos nuevos). No modifica el plan.

## Bot de Telegram

El bot corre como `python3 -m whatamicraft.studio.telegram_bot run`. Solo atiende el chat configurado en `telegram.json`; ignora mensajes y callbacks de otros chats. Mantiene `offset`, mensajes enviados y feedback pendiente en `telegram-state.json`, y usa bloqueos de archivo para evitar acciones simultáneas.

### Comandos observados

| Comando | Acción |
|---|---|
| `/start`, `/ayuda`, `/help`, `/menu` | Muestra menú y botones |
| `/generar [bloque]` | Dispara producción de un video (con bloque opcional) y respeta límites |
| `/intro`, `/intros` | Genera una vista previa de intro o elige/rota una guardada |
| `/lab` | Dispara el taller creativo de escenas/pistas |
| `/estado` | Estado de servicios, colas, automatizaciones y corridas |
| `/pendientes` | Reenvía videos y escenas pendientes de aprobación |
| `/cola` | Muestra la cola de publicación |
| `/pausar`, `/reanudar` | Pausa o activa los envíos automáticos de Studio |
| `/reiniciar` | Pide confirmación y solicita reinicio de la mini PC si el permiso está configurado |
| `/historial`, `/ideas` | Historial de intentos y creación de ideas (**dev**; no observado activo en producción) |

### Acciones por botón

- **Video pendiente:** Aprobar y programar, Guardar en inventario (`ready`) sin programar, Rechazar, Pedir cambios con prompt, Regenerar.
- **Escena/demo:** Aprobar o Descartar; enviar prompt de feedback en caso de fallo.
- **Intro:** elegir una guardada o rotación automática; guardar o descartar una vista previa.
- **Menú:** estado, cola, pendientes, disparar video/taller e iniciar reinicio con confirmación.
- **Revisión por partes (dev):** elegir tramo y responder al mensaje del bot con el cambio propuesto.

Los mensajes de aprobación incluyen resumen de horario, redes, título y descripción; las acciones de programación solo se ejecutan si la cuenta y el hash del video siguen siendo válidos.

## Protección y límites

- **Sin publicación por Telegram directa:** los botones crean reservas o mueven inventario; el trabajador de Studio es quien habla con las redes.
- **Configuración sensible:** `telegram.json` y `accounts.json` contienen credenciales y viven fuera de Git con permisos privados. No mostrarlos ni incluirlos en respaldos compartidos.
- **Acceso local:** el túnel SSH es la vía prevista para Studio desde otra máquina. No exponer el puerto 8767 en `0.0.0.0` ni agregar proxy público sin autenticación y decisión explícita.
- **Reinicio:** `/reiniciar` depende de un permiso de sudo acotado instalado por `deploy/harden-minipc.sh`. Si no está, el bot informa el comando de instalación; no ejecutarlo automáticamente.
- **Dos escritores:** Studio y el bot comparten datos. No usar ambas interfaces para aprobar, pausar o programar el mismo bloque al mismo tiempo.
