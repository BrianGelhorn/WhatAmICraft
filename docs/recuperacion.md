# Backup and recovery

The recovery of WhatAmICraft is not just code: you have to preserve the inventory, the publication status, the account configuration, the tasks of OpenClaw and the voice-taking. **No restoration was tested during the audit**; the steps of this page are operational proposals to be validated with permission.

## What to back up first

| Priority | Date | Location / observation | Why it matters |
|---|---|---|---|
| Critical | Account and boto configuration | `accounts.json`, `telegram.json`, `narration/elevenlabs.json`, `render.env` | Without credentials it is not published, not verified or synthesized. It must be kept encrypted and separated from common data |
| Critical | State of publication | `social.sqlite3` (with WAL/SHM consistent) | Contains reservations, remote IDs, phases and metrics. Restoring an old blind copy can double publications |
| Critical | Inventory and queues | `pending_review/`, `pending_scenes/`, `ready/`, `published/`, `rejected/` | Approved videos, pending items and final file |
| Critical | Living configuration of OpenClaw | Database/state of the gateway and list of automations | The prompt and the registered tasks do not live only in Git |
| High | Voice-taking | `narration/alex/` and cache directed | Replacing them consumes credits and time |
| High | Code and Prompts | Git of both machines more difff local changes, `deploy/daily-prompt.txt`, `editorial.py` | The two copies have unconfirmed changes |
| High | Workshop data and history (dev) | `attempts/`, `fragment-review.sqlite3`, `fragment-library/`, `intro-history.sqlite3`, worktrees | Resumption and review by parties |
| Average | Existing Logs and Copies | `backup-daily-*`, journals | Diagnosis and possible partial recovery; check integrity before trusting |

Backups should not be on the same disk or exposed in a repository or public service. A backup with tokens should be encrypted and restricted.

## Consistent SQLite backups

Do not copy an active `social.sqlite3` database without its WAL files. The following example reads from a read-only connection using the SQLite backup API. Choose a new, private destination before running it:

```bash
python3 - <<'PY'
import sqlite3
from pathlib import Path
src = Path.home() / '.local/share/whatamicraft' / 'social.sqlite3'
dst = Path('/tmp/opencode/whatamicraft-social-backup.sqlite3')  # example destination; verify before use
dst.parent.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(f'file:{src}?mode=ro', uri=True)
try:
    out = sqlite3.connect(dst)
    with out:
        con.backup(out)
    out.close()
finally:
    con.close()
print(dst, dst.stat().st_size)
PY
```

This **Write the destination file** but does not change the production database. Run it only in an authorized window and verify that the resulting file can be opened with `PRAGMA integrity_check`. Do the same with `intro-history.sqlite3`, `fragment-review.sqlite3` (dev) and the OpenClaw gateway base if applicable.
This **writes the destination file** without modifying the production database. Run it only during an authorized maintenance window. Open the result and run `PRAGMA integrity_check`. Repeat for `intro-history.sqlite3`, `fragment-review.sqlite3` (dev) and the OpenClaw gateway database where applicable.
For the rest of the directory, use a copy tool that preserves temporary permissions and excludes:
`rsync -a` or `tar` to a protected destination, with an explicit list. Check the free space before and do not copy `lab-renders/` if not needed.

## Proposed restore procedure

Never restore over production without authorization and without first preserving the current state. Steps:

1. **Freeze activity and record the current state.** Confirm no render, upload, agent run or approval is in progress. Record service status, branch, commit and local changes. Back up even a damaged installation: it may contain newer remote IDs.
2. **Stop only the necessary services.** Stop the Studio and Telegram user services to prevent writes during recovery. Leave the OpenClaw gateway running unless restoring its state.
3. **Restore to a test directory first.** Run `PRAGMA integrity_check`, compare post counts by phase and verify referenced videos. Only then restore the data directory with the correct permissions (`0700` for directories and `0600` for secrets).
4. **Reconcile `social.sqlite3`.** Check each platform for posts published since the backup. Never resubmit a reservation that may have gone live. If only local state was lost, linking confirmed posts manually can be safer than restoring an outdated queue.
5. **Restore complete videos.** Restore the matching trio (`.json`, `.png`, `.mp4`) and `review.json`. An incomplete set fails `inventory.validate`. Never pair a backed-up MP4 with a different catalog card.
6. **Restore configuration.** Restrict access to `telegram.json` and `accounts.json`. Verify credentials through Studio or account checks. Never print them. Rotate any credentials suspected of exposure.
7. **Start one service at a time.** Start Studio first and verify the publishing pause state before proceeding. Start Telegram next. Check logs, `/hello`, queues and accounts before enabling publishing.
8. **Verify OpenClaw.** If the gateway was lost, check registered jobs. Only recreate them with permission: `register-crons.sh` removes and recreates jobs by name. Verify schedules and models and check for unintended runs.

## Recover code and local changes

- Before any update or rollback, save `git diff`, `git diff --cached`, the list of untracked files and a copy of the checkout, including `editorial.py` and `deploy/daily-prompt.txt`.
- To go back, use a revised branch or commit and apply a controlled change; do not make `reset --hard` or `clean` on the production checkout.
- The Lenovo copy is regenerated from the mini PC in each work and may contain any remaining or a different version. Do not use it as code or private data back-up.
- If the development check was lost, private data and published videos are still on the mini PC; they are not on Git.

## Recover an interrupted run

- **Production:** If the video did not reach `pending_review`, review order `editorial/<id>/` and the logs. An order is over 60 minutes and cannot be reused twice; do not edit `started` to force the same ID. A new attempt can reuse the cached voice, but consumes another execution and possibly render.
- **Dev:** `attempts/<id>/state.json` retains the stage. An interrupted attempt is paused; it can be inspected and continued with `python3 -m whatamicraft.studio.auto_produce --resume ID` (Operation that can synthesize voice or render; it requires authorization). If the render failed, it is repeated from a saved script and audio; if the copy or delivery failed, the render is kept.
- **Part-by-part review (dev):** the notes are tied to the MP4 hash. If another version is generated, the previous notes are not moved alone and remain as a history; see [History and fragments (dev)](fragmentos.md).
- **Scenes from the workshop:** If a demo was rejected, the branch and worktree can continue in `lab-worktrees/`. Read `scene.json` and feedback before deciding whether to retake or to discard.

## Post-recovery checks

- The listed tails and `social.sqlite3` counts match what is expected.
- `/hello` responds and all three services are active.
- The accounts are verified without token errors.
- There are no unexpected `review` posts or ongoing uploads.
- Automations exist, are enabled and there is no run fired by restoration.
- A restoration test copy was performed in an isolated environment, not just in production.

## Watchdog SSH del mini PC

En Debian, desde la raíz del repo:

```bash
sudo install -m 755 deploy/ssh-guard/ssh-guard /usr/local/sbin/
sudo install -m 644 deploy/ssh-guard/ssh-guard.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ssh-guard.timer
sudo systemctl start ssh-guard.service
sudo journalctl -u ssh-guard.service -n 10
systemctl list-timers ssh-guard.timer
```

Verificá que aparezca SSH OK. Si existía el timer de usuario, desactivalo entonces con
`systemctl --user disable --now ssh-guard.timer`. Antes de mantenimiento intencional,
pará el timer de sistema y volvé a iniciarlo al terminar.

Controla el servicio y el intercambio de claves en 127.0.0.1:22 cada minuto;
no prueba el acceso desde la LAN ni la autenticación. Intenta rehabilitar SSH,
arrancarlo o reiniciarlo desde el segundo fallo, reinstalar openssh-server desde
el tercero y reiniciar el equipo desde el quinto si SSH está habilitado y sigue
sin responder. Reinstalación y reinicio tienen límites independientes de 24 h
en /var/lib/ssh-guard. Conserva la configuración local: una configuración inválida
puede requerir intervención por consola.
