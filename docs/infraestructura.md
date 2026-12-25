# Infrastructure

The mini PC maintains the queue even when the Lenovo is offline. **A responsive bot does not prove the render worker is available.** Set `MINIPC_USER` to your SSH login on the mini PC before using the connection examples.

| Node | Responsibility | Observed state |
|---|---|---|
| Development machine | Edition, testing and manual in `~/Documents/WhatAmICraft` | Branch `dev`, Python 3.14.4, MkDocs 1.6.1 |
| `${MINIPC_USER}@192.168.0.106` | Control 24/7. Checkout `~/WhatAmICraft`, private data in the user's home | Debian 13, Python 3.13.5. Three active and enabled services. Studio listens in `127.0.0.1:8767` |
| `whatamicraft@192.168.0.202` | Lenovo IdeaPad Slim 3. Composites and encodes videos, intros and resource-intensive demos. | The SSH probe from the mini PC succeeded. The audit did not include a full render. |

## User services on the mini PC

| Unit | Execute | What is lost if it stops |
|---|---|---|
| `openclaw-gateway.service` | Existing Gateway, tasks and agents | Assisted execution and automations. Do not create a second gateway. |
| `whatamicraft-telegram.service` | `python3 -m whatamicraft.studio.telegram_bot run` | Menu, review messages, commands, regular update consultation. |
| `whatamicraft-studio.service` | `python3 -m whatamicraft.studio.server serve` | Local HTTP, publishing worker and metric update. |

Studio and the bot run as separate processes sharing files and SQLite, not as isolated API clients. The bot can also instantiate `Studio` to schedule posts. Both units use `deploy/runtime.sh` and `Restart=on-failure` with a five-second delay. Enabling a unit does not guarantee startup without a login. On the mini PC, run `loginctl show-user "$USER" -p Linger`.

## Connections and boundaries

- **Operator → Studio:** HTTP by loopback. From the development machine you can use the tunnel [local access](interfaces.md#open-studio). The site MkDocs is another process, port 8017.
- **Bot → Telegram:** Outgoing API and update survey. The set-up chat identifies the accepted origin. No need to post Studio on the LAN.
- **Agent → Generator:** local commands with JSON. ElevenLabs receives the script to synthesize the voice. Social providers receive the approved files; they do not intervene in the drawing.
- **Control → Lenovo:** SSH and rsync with control user credentials. The entire private library is not sent and a web service is not installed on Lenovo. Check which folders are synchronized before adding a secret to the tree.
- **OpenClaw → observability:** Read-only queries to the gateway base and execution records, which are not `social.sqlite3`.

## Remote rendering contract

`remote_render.py` interprets the configuration loaded by `deploy/runtime.sh`. In the time of the audit: configured host, relative repository `WhatAmICraft`, six workers, limit of 600 s and local replacement deactivated.

1. Verify SSH and synchronize `whatamicraft/` and `deploy/`. The node code is a **copy of implementation**. The synchronization of the package uses the deletion of leftovers.
2. Synchronizes `bank/` and `intros/` of Edwin Arenas if there are, plus the necessary voice files. The directed production takes travel with the work; in dev you can travel a saved plan.
3. Run the generator with the remote reshipment off. Work uses `~/render-jobs/job-…/out`; the main repository is shared, experiments can use a work checkout within the job directory.
4. Bring the artifacts and then try to clean the remote directory. Do not use that directory as a backup. Two works that synchronize different versions against the same main copy can be interfered.

**If SSH fails** the directed workflow should not load the heavy render on the mini PC. The diagnosis begins in [Lenovo not responding](incidentes.md#lenovo-not-responding).
