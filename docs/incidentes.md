# Troubleshooting

These checks are read only. Do not restart services, do not release renders, do not run `send-pending`, do not reinform publications and do not delete files until you have evidence and authorization. Do not paste tokens, `accounts.json`, `telegram.json`, `render.env` or private message bodies in the diagnosis.

## Quick reference

| Symptoms | Start with |
|---|---|
| Studio does not open or give connection error | [Services and Studio](#services-and-studio) |
| A video does not come out or the remote render fails | [Lenovo not responding](#lenovo-not-responding) |
| The bot doesn't answer or the pending item doesn't come | [Bot Telegram](#telegram-bot) |
| The daily task was not carried out | [OpenClaw and automation](#openclaw-and-automation) |
| A post was jammed, duplicated or in review | [Publications](#stalled-posts) |
| The mini PC is slow, frozen or left without a disk | [Mini PC resources](#mini-pc-resources) |
| Voice was spent or Alex shots missing | [Voice and cache](#narration-and-cache) |

## Services and Studio

In the mini PC:

```bash
systemctl --user status whatamicraft-studio.service whatamicraft-telegram.service openclaw-gateway.service --no-pager
systemctl --user show whatamicraft-studio.service whatamicraft-telegram.service -p MainPID -p NRestarts -p ActiveState -p WorkingDirectory
loginctl show-user "$USER" -p Linger
journalctl --user -u whatamicraft-studio.service -n 80 --no-pager
journalctl --user -u whatamicraft-telegram.service -n 80 --no-pager
```

Check that Studio responds locally without looking at the token:

```bash
ss -ltnp 2>/dev/null | grep 8767 || true
curl -sS --max-time 5 http://127.0.0.1:8767/hello
```

If you respond `/hello` but do not open from the development, check the tunnel [Open Studio](interfaces.md#open-studio)If the service is `failed`, `NRestarts` increases or the port does not listen, read the end of the journal and check the route of the runtime and the dependencies. Do not restart yet if there is an ongoing upload; write down the state.

## Lenovo not responding

The Lenovo is the render node (`whatamicraft@192.168.0.202`). A failure is seen as SSH error, timeout or failed remote render; the directed production **No.** does local fallback (`WAC_RENDER_FALLBACK=0`).

From the mini PC, without showing the key:

```bash
ssh -o ConnectTimeout=5 whatamicraft@192.168.0.202 hostname
```

If you do not answer:

1. Confirm that the Lenovo is on, in network and that the IP did not change.
2. In the mini PC, check that `render.env` exists and has the expected variables without printing the key; check that the referenced SSH key exists and has private permits.
3. Review basic connectivity and, if possible, the state of SSH in Lenovo.
4. Search Studio / OpenClaw on logs the exact `remote_render` error and if a half-job was left on `~/render-jobs/` remote. Do not assume that that directory is backup.
5. If the Lenovo returns, give up only when the operator authorizes it. A video that did not reach `pending_review` still does not exist for review; nothing is published for a failed render.

The Lenovo must not load the heavy render on the mini PC as an improvised replacement: the mini PC has little memory and the local render can affect services. If `--local` is authorized or the fallback is changed, do so with memory tracking.

## Telegram bot

Symbol: the bot does not answer, they do not arrive pending or respond late.

- Check `whatamicraft-telegram.service` and your journal as above.
- Confirm that `telegram.json` exists with private permits and that the bot is not on pause or blocked by another process. **Do not print the token**: inspect only field or boolean names with a secure script.
- Check that there are no two instances of the boot or offset or network errors.
- Since Telegram, `/estado` shows services, automations, tail and race. `/pendientes` only resends items in state `pending`; if a video was approved or rejected, it does not reappear.
- If a callback fails, the message usually says the error; do not repeat the click on an approval or reprogramming without knowing if the operation was applied. First consult the queues and `social.sqlite3` in read-only mode.

## OpenClaw and automation

Symbol: no new video at the scheduled time or workshop does not run.

- Check `openclaw-gateway.service` and his logs.
- See that the tasks `whatamicraft-daily-video` (10:00 ART) and `whatamicraft-creative-lab` (Tuesday and Friday 04:00 ART) exist, are enabled and keep their models/schedules. The Study Activity view reads the basis of OpenClaw in read mode only and is the safest way to look at rushes and results.
- Distinguish between **not implemented** (gateway, cron, time zone, automation status) and **task performed with error** (model, timeout, production command, remote render, `skipped_max_pending`).
- Check the queue: if there are `max_pending` videos waiting for approval, `editorial brief` returns `skipped_max_pending` per design.
- Remember that the live prompt may differ from `deploy/daily-prompt.txt`. Do not run `register-crons.sh` as a diagnosis: it erases and recends tasks.

## Stalled posts

Symbol: a post does not appear published, appears in `review`, it was left in `processing` or there is suspicion of duplication.

1. See in reading only `social.sqlite3` and see phases, `remote`, `error`, `updated` and `due` per block and network (see [Persistence](persistencia.md)).
2. Look at the real social account before any action. A transport error in `uploading` / `finishing` / `processing` may have left the video posted even if the database has no confirmation.
3. Check the journal of Studio and the state of pause (`flags.paused`). If Studio is paused, the reservations are not issued.
4. If the account expired (`GrantExpired`), `uid` / `name` was deleted and reconnect/verify the account was required in Studio before retrying.
5. If the post is `review` with token/permission error, do not insist with reattempts; correct the account or permissions.
6. If it is already published with remote ID, use **Vinular** in Studio to move to `live` with actual date and URL; do not retry. If the video was posted out and there is no row, it can also be linked.
7. **TikTok:** review the [warning of TikTok](publicacion.md#tiktok-warning). The interface can speak of draft even if the delivery is configured as public (`publishNow: True`, `draft: False`). Do not approve or retry to TikTok without checking the profile and the delivery in Zernio.

Do not edit rows of `posts` by hand or delete `social.sqlite3` to unravel. If an exceptional correction is needed, back up the database and do it with permission.

## Mini PC resources

```bash
free -h
df -h ~
uptime
systemctl --user --failed --no-pager
journalctl --user -p warning -n 80 --no-pager
```

- **Full disc:** usually come from renders, `lab-renders`, worktrees, temporary videos or backups. Do not delete `published/`, `pending_review/`, `pending_scenes/`, `narration/alex/`, `attempts/` or unbacked bases.
- **Memory:** The mini PC is dimensioned to coordinate, not to heavy reels. Check if a local process of FFmpeg or Python of the hung reels was left; do not kill the worker of Studio during a publication.
- **Unexpected freezing or rebeginning:** `deploy/harden-minipc.sh` documents the `intel_idle.max_cstate=1` and zram setting for this hardware, but it was not executed in this audit. Any start or restart changes require authorization.
- **Reboot from Telegram:** `/reiniciar` requests confirmation and uses a cut-off permit if installed. Do not use it as a first diagnostic measure.

## Narration and cache

- Before you authorize a synthesis, check if the take exists in `narration/alex/<block>/` or on the corresponding directed route. Dev and production can use names/metadata different.
- A ElevenLabs failure can occur by a defeated key, quota or network; you don't have to retry in loop generating new renders. The error is seen in logs and the attempt is failed or without voice as the case may be.
- Do not print `narration/elevenlabs.json`. Do not delete clad shots to clean; they are paid input and difficult to rebuild.
