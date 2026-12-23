# Studio, Telegram and API

The local Studio website, Telegram bot and Activity/Architecture views share a private data directory. None is a public service.

## Open Studio

Studio listens only to the loopback (`127.0.0.1:8767`). When hosting the dashboard in local, it includes the manual compiled in `http://127.0.0.1:8767/docs/` (requires `mkdocs build`) and a link. **Manual** on the navigation bar. You don't need to open the port in the LAN or publish it. From the development machine you can access it with an SSH tunnel:

```bash
ssh -L 8767:127.0.0.1:8767 "${MINIPC_USER:?Set MINIPC_USER to the mini PC login}@192.168.0.106"
```

Then I opened in the local browser `http://127.0.0.1:8767`. The local Studio token can be accessed on the mini PC with:

```bash
PYTHONPATH=$HOME/WhatAmICraft bash $HOME/WhatAmICraft/deploy/runtime.sh \
  /usr/bin/python3 -m whatamicraft.studio.server token
```

Do not stick that token into messages, catches or issues. Studio inject the token into the served page and require the `X-Studio` header in its API endpoints; it also applies the origin `http://127.0.0.1:8767`, `Content-Type: application/json` and that the request comes from loopback. The dots `/hello` returns the hash to check that the service responds without revealing it.

## Studio sections

| Route | Section | Main function |
|---|---|---|
| `/` | Home | General status, inventory and access |
| `/metricas` | Metric | Latest data, experiments and manual synchronization of metrics |
| `/publicaciones` | Publications | Video review, scheduling, calendar, network accounts, cover, editing, links, reattempts and withdrawal |
| `/cuentas` | Accounts | Verification and connection of social accounts and configuration of narration/Telegram according to local view |
| `/actividad` | Activity | Services, memory/disk, queues, OpenClaw runs and writing logs |
| `/arquitectura` | Architecture | Modules map, static audit, simulation/test videos per layer |
| `/plan` | Plan | Roadmap of real reusable and metric parts of the engine |

API actions are grouped into:

- **Metric:** `sync`, `latest`, `experiment`.
- **Publications:** `schedule`, `pause`, `cancel`, `retry`, `link`, `retire`, `reset_inbox`, `edition`, `thumbnail`.
- **Accounts:** `probe`, `connect`, `recent`.

In dev there are also `/api/attempts` and `/api/fragments` for the history of attempts and review by parts. No such screens were observed in the active production service; no assumption that they are deployed.

### Diagnostic views

- **Activity:** check user services, memory and disk use, review queues, OpenClaw executions and recent log. Tokens and keys are written before showing them; even so, treat the view as private information. It is read only except for normal Studio actions.
- **Architecture:** It runs `architecture.py` regardless of the engine or read user settings. It shows modules, dependencies, known baseline cycles and new findings. Actions - try, simulate, and videos - can launch an isolated simulation or test render; not use them in production without authorization.
- **Plan:** Read `roadmap.json` and calculate live metrics (episode cards, actions, cover of outings, crosses to Cairo, new findings).

## Telegram bot

The bot runs like `python3 -m whatamicraft.studio.telegram_bot run`. It only attends the chat set up in `telegram.json`; it ignores messages and callbacks of other chats. It keeps `offset`, messages sent and feedback pending in `telegram-state.json`, and uses file blocks to avoid simultaneous actions.

### Available commands

| Command | Action |
|---|---|
| `/start`, `/ayuda`, `/help`, `/menu` | Show menu and buttons |
| `/generar [block]` | Shoot a video production (with optional block) and respect limits |
| `/intro`, `/intros` | It generates a prior view of the intro or selects/rotates a saved one |
| `/lab` | Shoot the creative workshop of scenes/clues |
| `/estado` | Status of services, queues, automations and runs |
| `/pendientes` | Resends videos and scenes pending approval |
| `/cola` | Show the publication queue |
| `/pausar`, `/reanudar` | Pause or activate Studio automatic uploads |
| `/reiniciar` | Request confirmation and request reboot of the mini PC if the permit is configured |
| `/historial`, `/ideas` | History of attempts and ideas (**dev**; not observed as active in production) |

### Button actions

- **Video pending:** Approval and schedule, Save in inventory (`ready`) without scheduling, Reject, Ask for changes with prompt, Regenerate.
- **Scene/demo:** To approve or discard; send feedback prompt in case of failure.
- **Intro:** choose a saved or automatic rotation; save or discard a preview.
- **Menu:** status, tail, pending items, shoot video/workshop and start restart with confirmation.
- **Part-by-part review (dev):** choose section and respond to the bot message with the proposed change.

The approval messages include a summary of the time, networks, title and description; the scheduling actions are only executed if the video account and hash remain valid.

## Safeguards and limits

- **No direct Telegram publication:** The buttons create reserves or move inventory; the worker of Studio is the one who talks to the networks.
- **Sensitive configuration:** `telegram.json` and `accounts.json` contain credentials and live outside Git with private permits. Do not show them or include them in shared backups.
- **Local access:** The SSH tunnel is the route planned for Studio from another machine. Do not expose port 8767 in `0.0.0.0` or add public proxy without authentication and explicit decision.
- **Reboot:** `/reiniciar` depends on a masked sudo permit installed by `deploy/harden-minipc.sh`. If it is not, the bot informs the installation command; do not run it automatically.
- **Two writers:** Studio and the bot share data. Do not use both interfaces to approve, pause or program the same block at the same time.
