# Installation and deployment

!!! warning "Sensitive procedure"
    None of this section was performed during the survey. Depleting, reboot or re- recording tasks changes the system in production and requires explicit authorization. The two checkouts have local changes; do not make `pull`, `merge` or `reset` blind.

## Observed state

- **Mini PC (`${MINIPC_USER}@192.168.0.106`):** Checkout `~/WhatAmICraft`. The local changes that were unconfirmed were supported in `~/whatamicraft-local-backup-20261217.tar.gz`, were integrated into `pre-main` (including ice performance) and the checkout was clean for automatic deploy. `~/.local/share/whatamicraft`; private runtime in `~/.local/opt/whatamicraft/runtime`; render configuration in `~/.config/whatamicraft/render.env`.
- **User services:** `openclaw-gateway.service`, `whatamicraft-studio.service` and `whatamicraft-telegram.service` active. Studio listens only in `127.0.0.1:8767`.
- **Remote render:** `WAC_RENDER_HOST=whatamicraft@192.168.0.202`, `WAC_RENDER_REPO=WhatAmICraft`, `WAC_RENDER_WORKERS=6`, `WAC_RENDER_TIMEOUT=600`, `WAC_RENDER_FALLBACK=0`, with SSH key set.
- **OpenClaw:** two enabled automations (`whatamicraft-daily-video` and `whatamicraft-creative-lab`) created outside Git.
- **Development:** `~/Documents/WhatAmICraft`, branch `dev` with the refactor, the editorial review and the documentation.

## Automatic deployment from `main`

**Assets at 17/12/2026.** The workflow `.github/workflows/deploy-production.yml` is fired with `push` to `main` (or `workflow_dispatch` over `main`) and runs `deploy/deploy-production.sh` on the self-hosted run of the mini PC (`[self-hosted, linux, x64]`).

The script:

1. Rejects the deploy if the production checkout has unsolved local changes; it does not use `reset --hard` or `clean`.
2. It makes `fetch` of `origin main` and is positioned in the verified commitment of `main` (`DEPLOY_SHA`).
3. Check that the private runtime can import Cairo and NumPy.
4. Upgrade the Studio and Telegram user units, and restart Studio first; wait for `/hello` to respond in `127.0.0.1:8767`.
5. It restarts after Telegram and checks to keep it active.
6. If something fails, return to the previous commitment and restart services with that code. If everything goes well, save the SHA deployed in `~/.local/share/whatamicraft/deploy-state/release-version`.

The deploy **No.** Play `~/.local/share/whatamicraft`, `~/.config/whatamicraft`, secrets, tasks of OpenClaw No. LenovoLa. Lenovo receives the code when the mini PC starts the next remote render, because `remote_render.py` synchronized `whatamicraft/` and `deploy/` by `rsync`.

The workflow requires that the self-hosted `MiniPc` runner be registered and active at GitHub. At 17/12/2026 it was reregistered as `MiniPc` with `self-hosted, linux, x64, mini-pc` tags and was online as a transitory user unit `whatamicraft-actions-runner`. The existing system unit is still enabled for startup, but it was inactive and could not be started without `sudo`; to leave it as a permanent service, it has to be executed `sudo systemctl restart "${RUNNER_UNIT:?Set RUNNER_UNIT to the installed runner unit}"`.

The Python stack replaced the previous Node/Remotion stack in `main`; from that promotion, each push to `main` shoots the deploy. The script rejects the deploy if the `~/WhatAmICraft` checkout retains local changes without reconciling; therefore the local changes were backed up and cleaned before promoting.

## Installation components

### 1. Private runtime

`deploy/deps.sh` verifies and installs in `~/.local/opt/whatamicraft/runtime` the packages needed for NumPy, Cairo, FFmpeg / ffprobe, Lato and fontconfig without running system maintenance scripts. `deploy/runtime.sh` weapon `LD_LIBRARY_PATH`, `PYTHONPATH`, `PATH` and `FONTCONFIG_FILE`, sets `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`, and loads `WAC_RENDER_*` of `render.env` variables only if they are not yet defined.

Do not replace this runtime with global facilities without reviewing how the units and CLI use it. A runtime change can break both the local render and inventory verification.

### 2. User units

`deploy/whatamicraft-studio.service` and `whatamicraft-telegram.service` are user units (`~/.config/systemd/user`), with `WorkingDirectory`, `PYTHONPATH`, `Restart=on-failure`, `RestartSec=5` and `Nice=5`. They use `deploy/runtime.sh` to run Python.

`deploy/install-minipc.sh` install or update these units, enable and **restart** both services. It was not run in this survey. For user services to survive without a session started, check the ingering:

```bash
loginctl show-user "$USER" -p Linger
```

The OpenClaw gateway is a separate service already in place. Do not create a second gateway or replace your units from this project.

### 3. Remote rendering settings

`~/.config/whatamicraft/render.env` contains private configuration; do not version it or show it complete. Fields interpreted by `remote_render.py` and `runtime.sh`:

- `WAC_RENDER_HOST`: SSH destination, e.g. `whatamicraft@192.168.0.202`.
- `WAC_RENDER_SSH_KEY`: private key route.
- `WAC_RENDER_REPO`: relative route or repository name in the remote node.
- `WAC_RENDER_WORKERS`: number of render processes.
- `WAC_RENDER_TIMEOUT`: limit in seconds.
- `WAC_RENDER_FALLBACK`: if it allows to render local when the remote fails; in observed production `0`.

The remote node needs the same Python / FFmpeg / Cairo/NumPy, SSH access and work checkout. `remote_render.py` synchronizes `whatamicraft/` and `deploy/` with overdraft, and the voice, bank and intro inputs. Do not treat the remote checkout as a source of truth or as a backup.

### 4. OpenClaw

The tasks are recorded with `deploy/register-crons.sh`. The script:

- use the OpenClaw binary of the existing gateway;
- the name of the previous tasks `whatamicraft-daily-video` and `whatamicraft-creative-lab`;
- recreate them with the prompts, schedules, models and timeouts defined in the same file and in `deploy/daily-prompt.txt`.

**Do not execute without permission:** It replaces the living tasks and can lose settings made directly in OpenClaw. The script is the high recipe, not the proof of what you are running.

## Proposed change procedure

Not implemented; it serves as a control list for an authorised intervention.

1. **Capture status and backup.** Note branch, commit, local changes and untracked files on both machines; back up data and configuration according to [Support and recovery](recuperacion.md). Confirm that there is no render, upload or running of agent in progress.
2. **Prepare change out of production.** Starting from a revised branch or worktree, with green architecture testing and audit. If you integrate dev changes, explicitly review data sheet compatibility, catalogue, render options and data scheme.
3. **Update code in a controlled way.** Take the change to the production checkout without excluding existing local changes: confirm them, move them to a branch or apply a revised patch. Do not use `git reset --hard` or `git clean` in production.
4. **Update dependencies only if needed.** If you changed the runtime, run `deps.sh` with permission and check the units before restart services.
5. **Reset a service at a time.** First Studio, then Telegram, or according to the change; verify `is-active`, the local port and the logs. The OpenClaw gateway is only reinitiated if the change requires it.
6. **Update OpenClaw if you changed your contract.** Edit the prompt/registration and reregister the tasks in a conscious way. Confirm schedules, models and that remain enabled.
7. **Check without shooting publications.** Open Studio, check `/hello`, check accounts/providers queues and status in reading mode. Do not generate a real video or send to networks as a test unless authorized.
8. **Watch the next run.** Check the log and result before you give the deployment for good. If something fails, do not retry publications - blind -: see [Review and publication](publicacion.md).

## Deployment risks

- Up new code to the mini PC without updating the contract can make the remote render synchronize an engine incompatible with the Lenovo.
- Update only the Lenovo and not the mini PC leaves two different versions between client and executor.
- Changing the catalog can make `inventory.validate` fail on videos already pending in `ready/`.
- Running `install-minipc.sh` restarts services; doing so during an upturn can leave posts in `review`.
- `register-crons.sh` is not idempowerful in a strict sense: it erases and recends works.
- The units use `Restart=on-failure`: a process that dies by configuration will be reinitiated without necessarily solving the problem.
