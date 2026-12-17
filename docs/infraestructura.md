# Infraestructura observada

La mini PC mantiene la cola incluso cuando la Lenovo está apagada. El costo de separar las máquinas es que **tener el bot activo no prueba que se pueda renderizar**.

| Nodo | Responsabilidad | Estado observado |
|---|---|---|
| Equipo de desarrollo | Edición, pruebas y manual en `/home/brian/Documents/WhatAmICraft` | Rama `dev`, Python 3.14.4, MkDocs 1.6.1 |
| `brian@192.168.0.106` | Control 24/7. Checkout `/home/brian/WhatAmICraft`, datos privados en el home del usuario | Debian 13, Python 3.13.5. Tres servicios activos y habilitados. Studio escucha en `127.0.0.1:8767` |
| `whatamicraft@192.168.0.202` | Lenovo IdeaPad Slim 3. Compone y codifica videos, intros y demos pesadas | La sonda desde la mini PC respondió `brian-IdeaPad-Slim-3-15IRH10`. No se hizo un render completo durante el relevamiento |

## Servicios del usuario en la mini PC

| Unidad | Ejecuta | Qué se pierde si se detiene |
|---|---|---|
| `openclaw-gateway.service` | Gateway existente, tareas y agentes | Ejecución asistida y automatizaciones. No crear un segundo gateway. |
| `whatamicraft-telegram.service` | `python3 -m whatamicraft.studio.telegram_bot run` | Menú, mensajes de revisión, comandos, consulta periódica de actualizaciones. |
| `whatamicraft-studio.service` | `python3 -m whatamicraft.studio.server serve` | HTTP local, trabajador de publicaciones y actualización de métricas. |

Studio y el bot son procesos separados con archivos y SQLite compartidos, no dos clientes aislados detrás de una API única. El bot también puede abrir una instancia de `Studio` para programar. Las unidades del proyecto usan `deploy/runtime.sh` y `Restart=on-failure` con cinco segundos de espera. Una unidad habilitada no demuestra que el gestor del usuario vaya a iniciarse sin sesión: verificá `loginctl show-user brian -p Linger`.

## Conexiones y límites

- **Operador → Studio:** HTTP por loopback. Desde el equipo de desarrollo se puede usar el túnel de [acceso local](interfaces.md#abrir-studio). El sitio MkDocs es otro proceso, puerto 8017.
- **Bot → Telegram:** API saliente y sondeo de actualizaciones. El chat configurado identifica el origen aceptado. No se necesita publicar Studio en la LAN.
- **Agente → generador:** comandos locales con JSON. ElevenLabs recibe el guion para sintetizar la voz. Los proveedores sociales reciben los archivos aprobados; no intervienen en el dibujo.
- **Control → Lenovo:** SSH y rsync con credenciales del usuario de control. No se envía toda la biblioteca privada ni se instala un servicio web en la Lenovo. Revisá qué carpetas se sincronizan antes de agregar un secreto al árbol.
- **OpenClaw → observabilidad:** consultas de solo lectura a la base del gateway y registros de ejecución. Esa base no es `social.sqlite3`.

## Contrato de render remoto

`remote_render.py` interpreta la configuración que carga `deploy/runtime.sh`. En el corte: host configurado, repositorio relativo `WhatAmICraft`, seis trabajadores, límite de 600 s y sustitución local desactivada.

1. Verifica SSH y sincroniza `whatamicraft/` y `deploy/`. El código del nodo es una **copia de ejecución**, no la fuente de verdad. La sincronización del paquete usa borrado de sobrantes.
2. Sincroniza `bank/` e `intros/` de Edwin Arenas si existen, más los archivos de voz necesarios. Las tomas dirigidas de producción viajan con el trabajo; en dev puede viajar un plan guardado.
3. Ejecuta el generador con el reenvío remoto desactivado. El trabajo usa `~/render-jobs/job-…/out`; el repositorio principal se comparte, los experimentos pueden usar un checkout de trabajo dentro del directorio del job.
4. Trae los artefactos y después intenta limpiar el directorio remoto. No uses ese directorio como respaldo. Dos trabajos que sincronizan versiones distintas contra la misma copia principal pueden interferirse.

**Si falla SSH**, el flujo dirigido no debe cargar el render pesado en la mini PC. El diagnóstico empieza en [Lenovo no responde](incidentes.md#lenovo-no-responde).
