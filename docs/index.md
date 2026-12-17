# WhatAmICraft · Manual técnico

**Corte del 17 de diciembre de 2026 · Uso interno.** Este sitio describe la instalación observada y el código de desarrollo. No es un monitor en vivo. Contiene rutas e IP privadas; no lo publiques en Internet.

WhatAmICraft produce quizzes verticales en inglés. El agente escribe pistas sobre hechos de Minecraft, Alex las narra y el motor Standard dibuja y mezcla el episodio. **Una generación exitosa deja un candidato, no una publicación.**

<div class="wac-map">
<div class="primary"><strong>01 · La mini PC coordina</strong>Telegram o reloj → una misma tarea diaria de OpenClaw → ficha, guion y voz.</div>
<div><strong>02 · La Lenovo renderiza</strong>Recibe código e insumos por SSH. Devuelve video, portada y metadatos. No decide qué publicar.</div>
<div><strong>03 · Studio conserva el estado</strong>La mini PC guarda los archivos, la revisión, las reservas por red y las métricas.</div>
<div class="gate"><strong>04 · La aprobación es humana</strong>Telegram → aprobar y programar, guardar en inventario, pedir cambios o rechazar. Cada red confirma su propio resultado.</div>
</div>

## ¿Qué necesitás resolver?

| Pregunta | Punto de entrada |
|---|---|
| ¿Qué versión está corriendo y qué falta subir? | [Comparación real](versiones.md) y [riesgos priorizados](estabilidad.md) |
| ¿Qué máquina debería revisar? | [Infraestructura](infraestructura.md) y [diagnóstico por síntoma](incidentes.md) |
| ¿Por qué una pista se repite? | [Guion y puesta en escena](motor.md), [datos](data.md) y [dirección creativa](agentes.md) |
| ¿Se puede retomar un intento? | [Flujo de producción](produccion.md) e [historial en dev](fragmentos.md) |
| ¿Se publicó dos veces o quedó esperando? | [Estados por red](publicacion.md) y [consultas de solo lectura](persistencia.md) |
| ¿Cómo cambio o recupero el sistema? | [Despliegue](despliegue.md), [recuperación](recuperacion.md) y [pruebas](pruebas.md) |

!!! warning "No confundir el repositorio con la instalación"
    La mini PC y el equipo de desarrollo no usan el mismo árbol de archivos. Las dos copias tienen cambios locales. El historial de intentos y la revisión por partes están en desarrollo; no se observaron en el servicio activo.

## Cómo leer el manual

**Producción** indica lo observado en la mini PC o su configuración al corte. **Dev** indica el árbol local, incluidos archivos sin confirmar. **Propuesta** identifica una decisión pendiente, no una función disponible. Los comandos de diagnóstico no inician renders ni programan publicaciones. Las instrucciones de cambio se identifican por separado.
