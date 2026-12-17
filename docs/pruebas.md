# Pruebas y documentación

Las pruebas unitarias y la auditoría estática son la red de seguridad para cambiar el motor y Studio, pero **no reemplazan** una prueba controlada contra la Lenovo, los proveedores sociales, OpenClaw ni una restauración. Durante este relevamiento no se ejecutó la suite ni se hicieron llamadas de red.

## Suite actual (dev)

El repositorio separa las pruebas del código:

- `tests/engine/`: catálogo y datos de Minecraft, composición, dificultad, quiz, ritmo, portadas, animación, texturas, remates, contrato de planos, biblioteca de SFX y motor.
- `tests/studio/`: actividad, arquitectura, inventario, servidor, Telegram, colas, intentos, fragmentos, intros, voz, copy, render remoto, roadmap y contrato de arquitectura.

Al corte, un conteo estático encuentra 27 archivos de prueba y 210 métodos `def test_`. **Ese número no es un resultado de ejecución**; la cantidad real de casos puede variar con subtests o cambios locales. No usar cifras de corridas viejas como certificación del estado actual.

Comandos documentados en el repositorio:

```bash
# Toda la suite
python3 -m unittest discover -s tests -t .

# Solo motor o solo Studio
python3 -m unittest discover -s tests/engine
python3 -m unittest discover -s tests/studio

# Auditoría estática de fronteras
python3 whatamicraft/studio/architecture.py
```

La guía de datos también usa `pytest` para un subconjunto:

```bash
python3 -m pytest -q tests/engine/test_block_catalog.py \
  tests/engine/test_minecraft_data.py tests/engine/test_difficulty.py
```

Ejecutar estas pruebas escribe cachés (`__pycache__`, `.pytest_cache`) y puede tocar archivos temporales; no debería modificar producción ni publicar. Aun así, correrlas en el checkout de desarrollo, no en el de producción sin autorización.

## Auditoría de arquitectura

`whatamicraft/studio/architecture.py` analiza el AST de `engine/` sin importar el motor ni leer credenciales. Clasifica módulos por rol y marca cruces indebidos: pistas importando imagen/sonido/Cairo, imagen importando ElevenLabs, ensamble importando compositor, motor importando Studio/red. Compara contra `architecture_baseline.json`; los ciclos históricos del baseline son conocidos y no bloquean, pero cualquier hallazgo nuevo debe investigarse. `tests/studio/test_architecture_contract.py` convierte esa regla en prueba.

La vista Arquitectura de Studio expone el mismo análisis y permite simulaciones aisladas. No usar sus botones de render/probar en producción sin autorización.

## Qué cubren y qué no

| Cubierto por pruebas unitarias / estáticas | No cubierto por la suite |
|---|---|
| Reglas de datos y validación de fichas | Render real en la Lenovo y tiempos de pared |
| Ritmo, textos y estructura de cues | Permisos y cuotas reales de Instagram/Facebook/YouTube/TikTok |
| Composición de capas y contrato de planos | Comportamiento efectivo de Zernio/TikTok (incluida la discrepancia de borrador/público) |
| Inventario, colas, locks y validación de trío | Restauración real de backups y recuperación tras corte de luz |
| Rutas de publicación con dobles y estados | Dos corridas reales simultáneas contra el mismo render remoto |
| Bot, callbacks y servidor local | Tareas registradas en OpenClaw, modelos vivos y prompts |
| Arquitectura estática y regresiones de imports | Publicación real y conciliación de métricas en cada red |

Los tests que usan archivos temporales y dobles de proveedores no necesitan credenciales reales; cualquier prueba que pudiera generar un render pesado o llamar a un proveedor debe revisarse antes de ejecutarla.

## Pruebas manuales que requieren autorización

**Propuesta de lista de control, no ejecutada:**

1. **Render local de borrador** en un directorio de salida descartable, sin tocar inventario, con `--voice off` si no se quiere gastar voz. Revisar que `verify.py` pase y mirar la hoja de contacto.
2. **Render remoto** de un bloque de prueba con `remote_render`, verificando SSH, sincronización, transferencia de vuelta y limpieza remota.
3. **Inventario** en un directorio `WAC_DATA` aislado: stage, aprobar sin programar, rechazar y validar que no se pise un pendiente existente.
4. **Publicación** solo con cuentas de prueba o en un entorno sandbox; nunca como “prueba” en las cuentas reales sin aprobación explícita.
5. **OpenClaw** en una tarea de prueba aislada, con modelo y límites acordados, sin tocar las tareas reales.
6. **Backup y restauración** completos en un entorno separado, incluyendo verificación de `integrity_check` y arranque de Studio/bot con datos restaurados.
7. **Reinicio de servicios y de la mini PC** en una ventana autorizada, comprobando recuperación de colas y aviso de arranque del bot.

## Documentación con MkDocs

El manual usa MkDocs 1.6.1 con tema Read the Docs, búsqueda, tablas, admoniciones y validación estricta de enlaces y anclas. Está configurado para escribir el sitio en `local/mkdocs/site` (ignorado por Git) y servir en `127.0.0.1:8017`. Además, el Estudio local sirve el sitio ya compilado en `http://127.0.0.1:8767/docs/` y muestra el enlace **Manual** en la barra de navegación cuando se levanta el dashboard en local:

```bash
# Instalar la única dependencia fijada (si hace falta)
python3 -m pip install -r requirements-docs.txt

# Validar y generar el sitio local
mkdocs build --strict

# Servir solo en loopback para revisión local
mkdocs serve --dev-addr 127.0.0.1:8017
```

`mkdocs build --strict` falla si falta una página de la navegación, si un enlace relativo no existe, si un ancla no coincide o si hay un enlace no reconocido. El sitio contiene rutas e IP privadas: no publicarlo en Internet ni subir `local/mkdocs/site` a un servicio público.

Al agregar o cambiar páginas:

- Mantener la separación entre **Producción observada**, **Dev** y **Propuesta**.
- Actualizar la fecha de corte y no presentar datos viejos como monitor en vivo.
- Verificar enlaces internos después de renombrar títulos, porque los anclas cambian con el texto.
- No incluir tokens, claves, capturas de configuración ni contenido de `accounts.json`, `telegram.json` o `render.env`.
