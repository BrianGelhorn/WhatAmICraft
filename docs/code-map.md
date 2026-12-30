# Code map

This map describes the tree of **development** production has a more flat engine layout (`whatamicraft/engine/*.py`) and not all new dev modules; the routes of this manual serve to understand responsibilities, not as a guarantee of parity.

## Overview

```text
WhatAmICraft/
├── whatamicraft/
│   ├── engine/            # Deterministic offline engine
│   ├── studio/            # Local Studio, inventory, Telegram, publishing and tools
│   └── paths.py           # Default local paths
├── deploy/                # Private runtime, systemd units, prompts and cron registration
├── tests/                 # Engine and Studio unit tests
├── docs/                  # This MkDocs manual
├── mkdocs.yml
├── requirements-docs.txt
└── local/                 # Git-ignored videos, voices, prototypes and research
```

## Engine (`whatamicraft/engine/`)

| Package / file | Liability |
|---|---|
| `generate.py` | CLI input and coordination of selection, rendering, portage and verification |
| `data/` | `catalog.json`, `block_rules.json`, `block_palettes.*`, `minecraft_data.*`, `block_catalog.py` |
| `planning/composer.py` | Combine data and rules to propose episode cards and families |
| `planning/difficulty.py` | Valid clues and calculate difficulty funnel / spoilers |
| `script/quiz_cues.py` | Cues Standard, texts, themes and cached voice load |
| `script/fragments.py` | Choreography and reusable manifests by fact |
| `script/intro_specs.py`, `epilogue_specs.py`, `thumbnail_specs.py` | Intro, pits and covers |
| `script/timeline.py` | Video Constants (30 fps) and Time Utility |
| `formats/formats.py` | `compile_quiz`: single via Standard / Edition 10 |
| `visual/` | Table and parts: `quiz_layers`, `intro_motion`, `epilogues`, `clue_scene`, `shots/`, textures, art and covers |
| `sound/` | `quiz_audio`, `intro_audio`, `sfx_library` |
| `production/` | `render.py` and `pipeline.py`: assembly FFmpeg and frames by shared memory |
| `quality/` | `pacing_check.py` (rhythm and reading) and `verify.py` (MP4 verification) |

The clue and script modules should not import Cairo or sound; the engine should not import ElevenLabs or the web panel. The static audit `architecture.py` verifies the borders and compares against `architecture_baseline.json`.

## Studio (`whatamicraft/studio/`)

| File | Liability |
|---|---|
| `server.py` | Local HTTP Studio, worker publishing/metrics, section and view API architecture/activity |
| `studio.html` | Local web interface; also includes accounts/Telegram/activity/architecture panels |
| `inventory.py` | Tryos inventory, card/media validation, classic reins tail and inventory CLI |
| `review_queue.py` | Colas `pending_review` / `pending_scenes`, staging, approval/rejection, scheduling and feedback |
| `social_api.py` | Network client: accounts, publication, statements, metrics and TikTok via Zernio |
| `copy_gen.py` | Title and description in English with AI, validation and fallback |
| `voice_synth.py` | ElevenLabs of Alex, cut by breaks and synchronized cues |
| `elevenlabs.py` | Local voice and credentials configuration for the narrative panel |
| `intro_lab.py` | Laboratory and catalogue of intros; history of choices/rejections |
| `remote_render.py` | Delegation of rein for SSH/rsync to Lenovo |
| `auto_produce.py` | Production Orchestra (voice, render, copy, staging, Telegram) with persistent attempts at dev |
| `editorial.py` | Daily order `brief/check/produce` with verified facts and top of pending items (without follow-up in production) |
| `attempts.py` | Persistent history, blocking and resumption of attempts (dev) |
| `fragment_review.py` | Notes/queue parts review and hash code file (dev) |
| `telegram_bot.py`, `telegram_api.py` | Bot of approvals, commands, callbacks, service health and Telegram HTTPS client |
| `activity.py` | Collector of only reading services, resources, OpenClaw runs, queues and written logs |
| `architecture.py`, `architecture_probe.py` | Static border audit and simulation/render isolated for view Architecture |
| `roadmap.py`, `roadmap.json` | Long-term plan and engine metrics calculation |
| `paths.py` (package root) | Local routes `~/.local/share/whatamicraft` and cache |

## Deployment and operations (`deploy/`)

| File | Use |
|---|---|
| `runtime.sh` | Load the private uncompressed runtime and `render.env` with `WAC_RENDER_*` variables, then run the command |
| `deps.sh` | Download and decompress APT packages in `~/.local/opt/whatamicraft/runtime` without maintenance scripts |
| `install-minipc.sh` | Installs/updates user units and units; restart Studio and Telegram |
| `whatamicraft-studio.service`, `whatamicraft-telegram.service` | User systems units |
| `register-crons.sh` | Creates/recreates the two automations of OpenClaw |
| `daily-prompt.txt` | Propt of the daily lane, also loaded in the recorded task |
| `harden-minipc.sh` | Adjustments of boot/power and reboot permit (required root; not executed) |

## Testing and documentation

- `tests/engine/`: data, catalogue, composition, difficulty, rhythm, quiz, portades, animation, textures, epilogos, plan and engine contract.
- `tests/studio/`: inventory, server, Telegram, queues, attempts, fragments, intros, voice, copy, remote render, activity, roadmap and architecture audit.
- `tests/studio/test_architecture_contract.py`: fails if the audit detects new findings; the historical cycles of the baseline do not block.
- `docs/` and `mkdocs.yml`: internal manual with strict validation of links.

## Recommended reading by task

- Change a clue or data: [Data from Minecraft](data.md) and [Script, image and sound](engine.md).
- Play publication or Telegram: [Review and publication](publishing.md) e [Interfaces](interfaces.md).
- Change the production flow: [From button to video](production.md), [Production against development](architecture.md#production-vs-development) and [Risks](architecture.md#risks-and-priorities).
- Before deploying: [Installation and deployment](deployment.md) and [Evidence](testing.md).
