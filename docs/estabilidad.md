# Risks and priorities

This order does not come from an automatic metric or an observed fall: **structural risks** visible in the code and in the configuration of the 17/12/2026. A high risk means that a common change can produce a wrong video, a duplicate publication or a loss difficult to rebuild.

!!! note "Scope"
    No reruns, publications, calls to suppliers, reinitiations or tests were carried out during the survey. **Proposal** are suggested decisions, not yet implemented.

## Risks by priority

| Priority | Risk | Evidence observed | Current mitigation / limit |
|---|---|---|---|
| High | **Two different and hand-edited trees** | Dev is in `dev` (`ec245eb`) with a large unconfirmed refactor. Production is in `feature/reels07-control` (`2a9af60`) with local changes and untracked files (`editorial.py`, `daily-prompt.txt`). | Git is not the effective source of what runs. A `pull` or a blind merger can break the contract to render or invalidate already published episode cards. |
| High | **The living configuration of OpenClaw is not in Git** | The tasks `whatamicraft-daily-video` and `whatamicraft-creative-lab` are recorded within OpenClaw. The daily prompt also exists as a file in `deploy/daily-prompt.txt`. | Edit the file does not update the recorded task; rerun `deploy/register-crons.sh` erases and recends both tasks. Models, schedules and promptts may differ from the repository. |
| High | **A single render node and a shared copy with erased** | The mini PC delegates to the Lenovo (`whatamicraft@192.168.0.202`, 6 workers, timeout 600 s, local fallback off). `remote_render.py` synchronizes `whatamicraft/` and `deploy/` with deletion of remaining files on a shared main repository. | If SSH fails, the directed production does not render. Two works with different versions can be stepped on the Lenovo. Remote copy is not backup or source of truth. |
| High | **TikTok: the interface text and actual delivery do not match** | The flow of Studio / Telegram speaks of draft and requests tray confirmation (`inbox`). Instead, `send_tiktok_draft` observed in dev and production sends `draft: False`, `privacyLevel: PUBLIC_TO_EVERYONE` and `publishNow: True`. | It was not tested against TikTok / Zernio. Until it was reviewed and corrected, **not to assume that TikTok remains as private draft**. It is the most urgent point before approving uploads to that network. |
| High | **Unconfirmed publications are not always reprehensible** | A transport error during `uploading`, `finishing` or `processing` leaves the post in `review` with unconfirmed delivery warning. The network may have received the file. | The reattempt requires checking account and destination, but the operator must check the actual profile before retrying. The base cannot know alone if the video was published. |
| Average | **The catalogue is a validation contract, not just data** | `inventory.validate` compares the file given with the current catalogue and requires `edition == 10` and Standard format. | Edit a tab, field or rule can invalidate a healthy MP4 in `ready/`. No automatic migration of pending items or published. |
| Average | **Two processes write the same state** | Studio and the Telegram bot are separate services. They share `social.sqlite3`, `telegram.json`, disk queues, `state.json` and file blocks. | There are WAL and `flock` blocks, but there is no single API or transactions covering files and base. Avoid manual editions and simultaneous actions on the same block. |
| Average | **Voice has cost and cache with inherited formats** | `voice_synth` consult the cache before synthesizing; you can call ElevenLabs if `allow_tts` is active. Dev and production use different cache names and metadata for directed takes. | Do not delete `narration/alex/` without backup. A change of voice code can reask for credits or leave orphan shots. |
| Average | **The backups exist, but there is no verified restoration** | `backup-daily-*` directories were observed in data and configuration copies of Telegram. No one was tried to restore or their full coverage was verified. | Unproven backup does not show recovery. [Support and recovery](recuperacion.md). |
| Average | **Private units and low-memory equipment** | The mini PC uses a runtime in `~/.local/opt/whatamicraft` and the profile of `runtime.sh`. The Lenovo concentrates the heavy render. | Reinstall system packages or force local render can break the environment or exhaust RAM. |
| Low | **Configuration privacy and login** | Documentation, routes, private IP and credentials files live in the same operating environment. | Do not publish this manual or paste tokens, `accounts.json`, `telegram.json` or `render.env` in messages or tickets. |

## Decisions before changing production

**Proposal not implemented:**

1. **Define a source of truth.** Choose if the next cut comes out of a clean `dev` commission or an integration branch created since production, with explicit review of the local changes of both machines. Do not make direct merge between the two trees.
2. **Freezing a picture of the current state.** Register code hashes, catalog, prompts, OpenClaw configuration and databases before any change. [Checks](versiones.md#repeat-the-audit) and [Support](recuperacion.md).
3. **Isolate the OpenClaw configuration.** Versify the prompts and treat the discharge as a deployment with revision. Do not run `register-crons.sh` without authorization: it eliminates and recreates the jobs.
4. **Close the TikTok contract.** Review the publication code and documentation of Zernio / TikTok; decide whether the correct behavior is draft or direct publication and align text, statements and evidence.
5. **Write contract evidence for the dangerous edge.** card/catalog validation, remote synchronization, publication states and TikTok discrepancy. Unit tests do not cover the actual credentials or the network.
6. **Try a complete restoration in an isolated environment.** To define what is lost acceptably (e.g., recent metrics) and what is irreplaceable (published videos, voice-taking, account configuration).

## What to avoid

- Do not interpret active service as healthy flow: Studio and the bot may be active although OpenClaw, SSH or a network fail.
- Do not regenerate or move in block `published/` or `ready/` to normalize the catalogue.
- Do not retry a post in `review` without first reviewing the social network.
- Do not delete `attempts/`, `pending_review/`, `pending_scenes/`, `narration/alex/` or `fragment-library/` to release space without authorization and backup.
- Do not update code or production settings during a daily run or an ongoing upload.
