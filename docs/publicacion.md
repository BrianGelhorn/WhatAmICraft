# Review and publishing

**Approval is a human decision.** Neither the daily job nor the creative lab publishes videos. Both submit candidates for review. Telegram approval or explicit Studio scheduling creates per-platform reservations in `social.sqlite3`. The Studio worker processes them one at a time.

## Production settings

`telegram.json` on the mini PC had, at the time of the audit:

| Field | Value |
|---|---|
| `slot_time` | `19:30` |
| `auto_schedule` | `true` |
| `max_pending` | `3` |
| `networks` | `instagram`, `facebook`, `youtube`, `tiktok` |

In addition, in `social.sqlite3` the `paused` flag was in `0`: the automatic publication was not paused. `max_pending` limits how many videos can expect approval; it does not limit how many posts you can have an account. `auto_schedule` decides whether to approve in Telegram program immediately the available networks or only moves the video to `ready/`.

## Approve, save, reject or regenerate

- **Approve and schedule (Telegram):** move `pending_review/<block>/` to `ready/<block>/`. With `auto_schedule` enabled, reserve the next free `slot_time` in `America/Argentina/Buenos_Aires` for each fully configured platform with a verified account (`uid`) and no previous post for the block. The form requires TikTok inbox confirmation.
- **Save in inventory:** move the block to `ready/` without scheduling. The note indicates that it is left for manual scheduling.
- **Reject:** move the candidate to `rejected/<block>[-timestamp]/` with `rejection.json`. The bot accepts a short reason after rejection.
- **Request changes or regenerate:** mark the item as `regenerate_requested` without publishing. The bot can start an agent run with the reviewer’s feedback.
- **Part-by-part review (dev):** add notes per section and hash review; see [History and fragments (dev)](fragmentos.md).

The approval uses the SHA-256 hash of the version shown: if the file changed between sending the message and clicking, the operation is rejected to not approve another version.

## Time slots and reservations

- `next_publish_slot` takes the next `HH:MM` daily in Argentine time that does not crash with another existing reservation. The Studio form also rejects two blocks in the same minute.
- Each row of `posts` identifies `(key, net)` as primary key. There is a unique index for `(net, remote)` when there is remote ID, to avoid recording twice the same remote video.
- Programming freezes the network-adapted copy and, before delivery, the chosen creativity (intro, cover, etc.). If the video edition changed, you have to look at the preview again before scheduling.
- The worker marks `heartbeat` and processes first expired reserves and then confirmations pending. If Studio starts a new base or without pause, it is born **paused** by design; it has to be explicitly resumed from Studio or `/reanudar`.

## Post states

| Phase | Meaning |
|---|---|
| `queued` | Scheduled reserve waiting for the worker's time or shift |
| `sending` | The worker took the reservation and is validating account, permits and a half |
| `uploading` | Start up; save the remote ID or container when it exists |
| `finishing` | Closing of the issue or preparation of publication |
| `processing` | The network is processing the video; the status is consulted |
| `container` | Instagram created a container and is waiting `FINISHED` to publish |
| `inbox` | Status returned by flow TikTok / Zernio when the remote ID is tray and not publication |
| `live` | The network confirmed the publication; `published` is saved and the remote ID is saved |
| `review` | Error, expired permit, unknown result or required manual action; requires review before touching |

A video goes to `published/` when **all** The rows of your networks are in `live` and the archived is run. If a network is in `review`, the block remains in `ready/` so as not to lose the status of the others.

## Platform behavior

| Network | How it publishes | Verification notes |
|---|---|---|
| **YouTube** | Resumable upload to the YouTube API with `privacyStatus: public`; then query `videos.status` | Once `live`, try to set the thumbnail. Before upload, `check_publishing` checks read and analytics permissions |
| **Facebook** | Start `video_reels`, upload MP4 and close with `video_state=PUBLISHED`; then check state | If Facebook rejects the video or expires, it will pass to `review`. Tone set at the end |
| **Instagram** | Create Reels container, upload or indicate HTTPS public URL according to account mode, wait `FINISHED` and call `media_publish` | It requires professional account and publication, reading and metric permissions. The ID can be container before it is post |
| **TikTok** | Use Zernio to raise the average and create the post; check the delivery status | **Open discrepance:** see below |

### TikTok warning

The code and the texts observed do not match:

- Studio asks for confirmation to send a TikTok draft. Zernio may return an inbox ID (`v_inbox…`). This leaves the post in `inbox`; `reset_inbox` clears drafts with no publication or metrics.
- However, in both development and production, `send_tiktok_draft` sets `draft: False`, `privacyLevel: PUBLIC_TO_EVERYONE` and `publishNow: True`, and confirms playback and explicit consent before creating the post.

**The audit did not test live TikTok or Zernio delivery.** Until the discrepancy is resolved, assume any TikTok approval could publish immediately and publicly.

## Retries, linking and removal

- **Cancel:** Just delete a row `queued`. It does not cancel an already started rise.
- **Automatically retry:** In the case of transport errors (DNS, disconnection, timeout or service temporarily dropped) in the pre-up check, Studio is waiting 1, 3, 5, 10 and 15 minutes between attempts. It keeps the original schedule and account. It does not program reattempts outside the first hour or for another Argentine date. The general pause remains a priority.
- **With remote ID:** If the status consultation fails, only revisit the same ID. Never automatically reboot the upload. If a post order could have been sent without a reply, it changed the account, expired a permit or exhausted attempts, it goes to review.
- **Telegram:** The bot reports the first failure and if there is a need for intervention. If there is no connection, there is a persistent warning per block and network with the last incidence. It is withdrawn when confirming the notice sent. Table `publication_retry` retains the reattempts and `publication_alert` the pending notices in `social.sqlite3`.
- **manually retry:** Only since `review`, with confirmation `checked` and the same original account (`uid`). It returns to `queued` at present time; if the video was more than an hour out, first you have to check the destination.
- **Tie manually:** allows to pass to `live` a post that was already published outside or whose ID was not confirmed. If it was already `live` with another remote ID, it requires to keep it. It supports `published`, `remote`, URL and manual metrics.
- **Remove block:** only if all the networks are `live`; move the block from `ready/` to `published/`. Do not delete videos or publications.
- **Resetar inbox (TikTok):** only for a post `inbox` without publication or metrics and with the exact remote ID; it is not a reattempt to publish.

## Metrics and reconciliation

The worker updates `live` metric posts each hour for the first ~ 76 hours and then every 24 hours, processing up to four per cycle; manual synchronization from Studio runs all posts. It keeps samples in `samples` with `api` or `manual` source. Experiment tags (`hook`, `difficulty`, `ending`, `format`) are stored in `flags` per block.

When starting, a row that has been left in an intermediate phase is marked to review: the process may have been interrupted after talking to the network and before saving the confirmation. **first look at the real account**; then link, retry or leave the result.
