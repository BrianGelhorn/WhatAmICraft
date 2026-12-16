# WhatAmICraft

Motor determinista de videos cortos (quizzes de bloques de Minecraft) y Estudio local de producción, métricas y publicación.

## Estructura del paquete

```text
WhatAmICraft/
├── whatamicraft/
│   ├── paths.py               # Rutas locales (~/.local/share/whatamicraft y ~/.cache/whatamicraft)
│   ├── engine/                # Motor determinista: Minecraft 26.4 offline, pistas, texturas oficiales,
│   │                          # capas Cairo (quiz_layers), audio ASMR (quiz_audio), miniaturas y remates
│   └── studio/                # Estudio web local (server.py), inventario (inventory.py), APIs sociales,
│                              # ElevenLabs (elevenlabs.py), arquitectura y plan
├── tests/                     # Toda la suite de pruebas separada del código de producción
│   ├── engine/                # Pruebas del motor
│   └── studio/                # Pruebas del Estudio, bot de Telegram y contrato de arquitectura
├── deploy/                    # Scripts de dependencias y runtime para Linux / mini PC
├── local/                     # Assets locales ignorados por Git (videos, voces, prototipos, investigación)
└── pyproject.toml
```

## Uso rápido

### Levantar el Estudio local
```bash
python3 -m whatamicraft.studio.server serve
```
Escucha únicamente en `http://127.0.0.1:8767`. Para consultar el token local:
```bash
python3 -m whatamicraft.studio.server token
```

### Generar un video de prueba (sin tocar el inventario)
```bash
PYTHONPATH=whatamicraft/engine python3 whatamicraft/engine/generate.py --block magma_block --out local/prototipos/test-magma
```

### Correr pruebas y auditoría de arquitectura
```bash
# Toda la suite (motor + Estudio, 196 pruebas)
python3 -m unittest discover -s tests -t .

# Solo motor o solo Estudio
python3 -m unittest discover -s tests/engine
python3 -m unittest discover -s tests/studio

# Auditoría estática de fronteras (0 cruces a Cairo, 0 hallazgos nuevos)
python3 whatamicraft/studio/architecture.py
```

## Datos locales (fuera del repositorio)

- `~/.local/share/whatamicraft/`: inventario (`ready/`, `published/`, `rejected/`), base SQLite (`social.sqlite3`), credenciales (`accounts.json`, `narration/elevenlabs.json`) y tomas cacheadas de ElevenLabs Alex (`narration/alex/`).
- `~/.cache/whatamicraft/`: JAR oficial de Minecraft 26.4 (`minecraft/`) y caché de simulaciones (`sim_media/`).
