# WhatAmICraft

Deterministic short-form Minecraft block quizzes and a local Studio for production, analytics and publishing.

## Package layout

```text
WhatAmICraft/
├── whatamicraft/
│   ├── paths.py               # Local paths (~/.local/share/whatamicraft and ~/.cache/whatamicraft)
│   ├── engine/
│   │   ├── generate.py        # Generation entry point
│   │   ├── data/              # Catalog, rules, palettes and Minecraft data
│   │   ├── planning/          # Clue selection and difficulty
│   │   ├── script/            # Script, timing and specifications
│   │   ├── formats/           # Adapts the plan to Standard, the only format
│   │   ├── visual/            # Drawing, animation (shots/), textures and covers
│   │   ├── sound/             # Audio events, mixing and narration
│   │   ├── production/        # Rendering and final assembly
│   │   └── quality/           # Validation and pacing
│   └── studio/                # Local web studio (server.py), inventory (inventory.py), social APIs,
│                              # ElevenLabs (elevenlabs.py), architecture and roadmap
├── tests/                     # Test suite, separate from production code
│   ├── engine/                # Engine tests
│   └── studio/                # Studio, Telegram bot and architecture contract tests
├── deploy/                    # Linux and mini PC dependency and runtime scripts
├── local/                     # Git-ignored videos, voices, prototypes and research
└── pyproject.toml
```

See the [engine data guide](docs/data.md) for episode cards, clue rules, and Minecraft data synchronization.

## Quick start

### Start Studio locally
```bash
python3 -m whatamicraft.studio.server serve
```
Studio listens only on `http://127.0.0.1:8767`. To retrieve the local token:
```bash
python3 -m whatamicraft.studio.server token
```

### Generate a test video without changing inventory
```bash
python3 -m whatamicraft.engine.generate --block magma_block --out local/prototipos/test-magma
```

### Run tests and audit the architecture
```bash
# Full suite (engine and Studio)
python3 -m unittest discover -s tests -t .

# Engine or Studio only
python3 -m unittest discover -s tests/engine
python3 -m unittest discover -s tests/studio

# Static boundary audit (no Cairo crossings or new findings)
python3 whatamicraft/studio/architecture.py
```

## Local data outside the repository

- `~/.local/share/whatamicraft/`: inventory (`ready/`, `published/`, `rejected/`), SQLite database (`social.sqlite3`), credentials (`accounts.json`, `narration/elevenlabs.json`), and cached ElevenLabs Alex takes (`narration/alex/`).
- `~/.cache/whatamicraft/`: Official Minecraft 26.4 JAR (`minecraft/`) and simulation cache (`sim_media/`).

[Review individual fragments and reuse scenes](docs/fragments.md)

## Documentation

Run `mkdocs serve` and open [the local manual](http://127.0.0.1:8017/). See [system context](docs/architecture.md) for diagram generation.
