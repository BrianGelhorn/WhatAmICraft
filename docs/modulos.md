# Mapa de código

Este mapa describe el árbol de **desarrollo** al corte. Producción tiene una disposición más plana del motor (`whatamicraft/engine/*.py`) y no todos los módulos nuevos de dev; las rutas de este manual sirven para entender responsabilidades, no como garantía de paridad.

## Estructura general

```text
WhatAmICraft/
├── whatamicraft/
│   ├── engine/            # Motor determinista y offline
│   ├── studio/            # Estudio local, inventario, Telegram, publicación y herramientas
│   └── paths.py           # Rutas locales por defecto
├── deploy/                # Runtime privado, unidades systemd, prompts y alta de crons
├── tests/                 # Pruebas unitarias de engine y studio
├── docs/                  # Este manual MkDocs
├── mkdocs.yml
├── requirements-docs.txt
└── local/                 # Videos, voces, prototipos e investigación; ignorado por Git
```

## Motor (`whatamicraft/engine/`)

| Paquete / archivo | Responsabilidad |
|---|---|
| `generate.py` | Entrada CLI y coordinación de selección, render, portadas y verificación |
| `data/` | `catalog.json`, `block_rules.json`, `block_palettes.*`, `minecraft_data.*`, `block_catalog.py` |
| `planning/composer.py` | Combina datos y reglas para proponer fichas y familias |
| `planning/difficulty.py` | Valida pistas y calcula el embudo de dificultad / spoilers |
| `script/quiz_cues.py` | Cues Standard, textos, temas y carga de voz cacheada |
| `script/fragments.py` | Choreografía y manifiestos reutilizables por hecho |
| `script/intro_specs.py`, `epilogue_specs.py`, `thumbnail_specs.py` | Recetas de intro, remates y portadas |
| `script/timeline.py` | Constantes de video (30 fps) y utilidades de tiempo |
| `formats/formats.py` | `compile_quiz`: única vía Standard / Edición 10 |
| `visual/` | Cuadro y piezas: `quiz_layers`, `intro_motion`, `epilogues`, `clue_scene`, `shots/`, texturas, arte y portadas |
| `sound/` | `quiz_audio`, `intro_audio`, `sfx_library` |
| `production/` | `render.py` y `pipeline.py`: ensamble FFmpeg y frames por memoria compartida |
| `quality/` | `pacing_check.py` (ritmo y lectura) y `verify.py` (verificación del MP4) |

Los módulos de pistas y guion no deben importar Cairo ni sonido; el motor no debe importar ElevenLabs ni el panel web. La auditoría estática `architecture.py` verifica las fronteras y compara contra `architecture_baseline.json`.

## Studio (`whatamicraft/studio/`)

| Archivo | Responsabilidad |
|---|---|
| `server.py` | HTTP local de Studio, trabajador de publicación/métricas, API de secciones y vistas de arquitectura/actividad |
| `studio.html` | Interfaz web local; también incluye paneles de cuentas/telegram/actividad/arquitectura |
| `inventory.py` | Inventario de tríos, validación de ficha/media, cola de renders clásica y CLI de inventario |
| `review_queue.py` | Colas `pending_review`/`pending_scenes`, staging, aprobación/rechazo, programación y feedback |
| `social_api.py` | Cliente de redes: cuentas, publicación, estados, métricas y TikTok vía Zernio |
| `copy_gen.py` | Título y descripción en inglés con IA, validación y fallback |
| `voice_synth.py` | Síntesis ElevenLabs de Alex, corte por pausas y cues sincronizados |
| `elevenlabs.py` | Configuración local de voces y credenciales para el panel de narración |
| `intro_lab.py` | Laboratorio y catálogo de intros; historial de elecciones/rechazos |
| `remote_render.py` | Delegación de render por SSH/rsync a la Lenovo |
| `auto_produce.py` | Orquestador de producción (voz, render, copy, staging, Telegram) con intentos persistentes en dev |
| `editorial.py` | Pedido diario `brief/check/produce` con hechos verificados y tope de pendientes (sin seguimiento en producción) |
| `attempts.py` | Historial persistente, bloqueo y reanudación de intentos (dev) |
| `fragment_review.py` | Notas/cola de revisión por partes y archivo de código por hash (dev) |
| `telegram_bot.py`, `telegram_api.py` | Bot de aprobaciones, comandos, callbacks, salud de servicios y cliente HTTPS de Telegram |
| `activity.py` | Recolector de solo lectura de servicios, recursos, corridas OpenClaw, colas y logs redactados |
| `architecture.py`, `architecture_probe.py` | Auditoría estática de fronteras y simulación/render aislado para la vista Arquitectura |
| `roadmap.py`, `roadmap.json` | Plan a largo plazo y cálculo de métricas del motor |
| `paths.py` (raíz del paquete) | Rutas locales `~/.local/share/whatamicraft` y caché |

## Despliegue y operación (`deploy/`)

| Archivo | Uso |
|---|---|
| `runtime.sh` | Carga el runtime privado descomprimido y `render.env` con variables `WAC_RENDER_*`, luego ejecuta el comando |
| `deps.sh` | Descarga y descomprime paquetes APT en `~/.local/opt/whatamicraft/runtime` sin scripts de mantenimiento |
| `install-minipc.sh` | Instala/actualiza dependencias y unidades de usuario; reinicia Studio y Telegram |
| `whatamicraft-studio.service`, `whatamicraft-telegram.service` | Unidades systemd de usuario |
| `register-crons.sh` | Crea/recrea las dos automatizaciones de OpenClaw |
| `daily-prompt.txt` | Prompt del carril diario, también cargado en la tarea registrada |
| `harden-minipc.sh` | Ajustes de arranque/energía y permiso de reinicio (requiere root; no se ejecutó) |

## Pruebas y documentación

- `tests/engine/`: datos, catálogo, composición, dificultad, ritmo, quiz, portadas, animación, texturas, epilogos, contrato de planos y motor.
- `tests/studio/`: inventario, servidor, Telegram, colas, intentos, fragmentos, intros, voz, copy, render remoto, actividad, roadmap y auditoría de arquitectura.
- `tests/studio/test_architecture_contract.py`: falla si la auditoría detecta hallazgos nuevos; los ciclos históricos del baseline no bloquean.
- `docs/` y `mkdocs.yml`: manual interno con validación estricta de enlaces.

## Lectura recomendada por tarea

- Cambiar una pista o dato: [Datos de Minecraft](data.md) y [Guion, imagen y sonido](motor.md).
- Tocar publicación o Telegram: [Revisión y publicación](publicacion.md) e [Interfaces](interfaces.md).
- Cambiar el flujo de producción: [Del botón al video](produccion.md), [Producción frente a desarrollo](versiones.md) y [Riesgos](estabilidad.md).
- Antes de desplegar: [Instalación y despliegue](despliegue.md) y [Pruebas](pruebas.md).
