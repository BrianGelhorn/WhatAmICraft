# Architecture

WhatAmICraft produces English-language Minecraft quizzes and coordinates publication. Only the Admin can approve a specific version for scheduling through Telegram.

**Target architecture.** The interactive diagram covers system context (C1), containers (C2), and components (C3) for the backend and render workers. The [infrastructure section](#infrastructure) describes the observed deployment.

<div class="c4-embed">
  <iframe allowfullscreen title="WhatAmICraft · Interactive architecture" src="assets/c4/index.html"></iframe>
</div>

[System context](#system-context) · [Containers](#containers) · [Infrastructure](#infrastructure) · [Production vs. development](#production-vs-development) · [Risks and priorities](#risks-and-priorities)

## System context

### Video lifecycle

1. **Production.** OpenClaw starts the editorial workflow. When a new take is needed, WhatAmICraft requests Alex’s narration from ElevenLabs.
2. **Review.** The Admin receives a preview in Telegram and can request edits or approve that version. Studio and the bot belong to WhatAmICraft; Telegram itself is external.
3. **Distribution.** For enabled accounts, WhatAmICraft talks directly to YouTube and Meta. It uses Zernio for TikTok. A submitted video is not necessarily a confirmed publication.

See [automation](automation.md) and [publishing rules](publishing.md).

### Diagram source

MkDocs regenerates the diagrams from `architecture/whatamicraft.c4` and the manual layouts in `architecture/.likec4/`.

## Containers

**C2 — Target architecture.** Studio and Telegram Bot are interfaces to one C# backend running on .NET. Production queues work in RabbitMQ instead of calling a specific machine over SSH. The backend uses Database for durable state and Media Storage for videos, covers and takes. The worker box represents one or more instances.

**Distributed rendering (target).** The backend and .NET Worker Services use RabbitMQ.Client with separate job and result queues. Each available worker takes one job at a time, reads inputs from Media Storage, renders with C# and FFmpeg, and writes outputs back to storage. Messages carry job IDs and asset references, not video bytes. Workers confirm result publication before acknowledging jobs. Production deduplicates results by job ID before registering a draft for review. Ansible provisions worker hosts; it does not dispatch jobs.

**Rendering boundary.** The existing engine uses Python. C# on .NET is the default for the next render engine. Consider Rust only for a measured bottleneck where the performance gain justifies maintaining a second language. The backend should exchange render requests and results through a language-neutral contract, without importing engine code.

### Backend modules (C3)

Select **WhatAmICraft Backend** to see how the backend modules interact with each other, the surrounding containers and external services. Each module has a distinct responsibility, not a separate deployment.

1. **Production** coordinates narration and distributed video rendering via RabbitMQ, tracks render jobs and deduplicates results by job ID in **Database**, stores voice takes and registers completed renders via **Media Management**, and hands off to **Packaging**.
2. **Packaging** owns titles, descriptions and thumbnails separately from video rendering: it requests titles and descriptions through **Agent Jobs** (which tracks AI jobs, queues and quotas in **Database** while running tasks on OpenClaw), saves titles and descriptions in **Database**, stores thumbnails via **Media Management** and submits the complete draft to **Review**. Title, description or thumbnail updates run through Packaging without re-rendering the video.
3. **Media Management** is the single backend gateway to **Media Storage** and links asset metadata to video records in **Database**. Production, Packaging, Quality Checks, Publishing and Telegram Bot all access media files through Media Management.
4. **Quality Checks** inspects draft media through Media Management (pacing, MP4 integrity, spoilers and asset validation) and records pass/fail results in **Database**. **Review** orchestrates both Quality Checks and human review via **Telegram Bot** (which fetches preview media through Media Management), persisting all feedback, rejections and approvals in **Database**. Packaging updates go to Packaging; video or script edits go through **Agent Jobs**, which triggers a revision render in **Production** so the new revision flows back through Media Management and Packaging for a new review.
5. **Scheduler** reads and reserves configured publish slots in **Database** (such as multiple daily schedules per platform), accepting only explicitly approved versions and preventing duplicate bookings. Immediate publication also requires explicit Telegram confirmation. **Studio** connects to Review (drafts and history), Scheduler (slots) and Publishing (delivery status and manual retries), without bypassing approval.
6. **Publishing** receives due posts, reads the approved video record, frozen titles/descriptions and linked asset reference from **Database**, reads the media files through **Media Management**, delivers them to the platforms, handles retries and logs delivery status in **Database**.

### Render Workers modules (C3)

Select **Render Workers (1..N)** in C2 to see how each worker instance turns a RabbitMQ job into a validated MP4 offline (without calling AI models or social platforms):

1. **Job Runner** consumes one render job at a time from **RabbitMQ** (`jobId`, episode parameters and voice/asset references), coordinates the local run, publishes the completion message to the results queue and **only then ACKs** the job so a crash never loses work.
2. **Asset Sync** is the worker's single interface to **Media Storage**: before rendering it downloads voice takes, textures and SFX into a local workspace; after encoding it uploads the final MP4 and metadata and returns the output references and SHA-256 hash to Job Runner.
3. **Episode Compiler** deterministically compiles clues, intro, epilogue, variant seed and voice timings into a 30 fps timeline and validates basic pacing before spending CPU on frame rendering.
4. **Frame Renderer** draws the four visual layers (background, subject/block scene, effects, HUD/overlay) at 1080 × 1920 and streams raw frames to Video Encoder.
5. **Audio Mixer** combines Alex's voice takes, 116 BPM music and SFX (with sidechain ducking and peak alignment) into the final stereo mix.
6. **Video Encoder** muxes frames and audio with **FFmpeg** into H.264/AAC MP4, runs a quick local `ffprobe` sanity check and hands the files to **Asset Sync** for upload.

### Change requests

In the current implementation, the bot handles **two different decisions**. A request for edits starts a review cycle. Only approval can schedule a post.

1. **Capture the request.** The bot saves the feedback against the exact video revision shown in Telegram. For example: “Keep the voice, but slow down the second clue.”
2. **Queue a correction.** The bot enqueues an edit task in **Agent jobs**, which manages concurrency, subscription quota fallbacks, and job state before running OpenClaw. The agent can update the copy alone or stage a revised video for review. The original stays intact while the agent works.
3. **Review again.** The bot returns the result to Telegram. A revised video needs its own approval. If the edit fails, the request can be retried or discarded. Neither action reserves a publishing slot.

**Architecture implication:** moving the bot means preserving access to review files and the correction workflow, not just the publishing database. An edit request needs a revision ID, a way to track progress and a way to return the result to the Admin.

### Approval workflow in production

1. **Telegram delivers the decision.** The bot checks the reviewed version and moves the approved files from `pending_review/` to `ready/`. With scheduling enabled, it reserves eligible platform slots in `social.sqlite3`.
2. **Studio picks up the reservation.** Its publishing worker reads the approved media and submits it when due. The worker runs inside Studio, not as a separate service.
3. **Each platform reports its own result.** Studio records the outcome in SQLite. YouTube and Meta receive direct uploads. Zernio handles TikTok delivery. Submission alone does not prove a post is live.

### Preview generation

OpenClaw starts the editorial workflow. The production job reuses cached Alex takes or requests new ones from ElevenLabs. In the current deployment, it sends work to the render worker over SSH and retrieves the video, cover and metadata. The production job stages the result for human review. The render worker cannot approve it.

This view focuses on the production, revision and approval paths. It omits optional triggers, retries and diagnostics. The production job is a command that runs to completion, not a permanent server. The remote worker also runs on demand. The bot can reuse production code in its own process.

### Agent job management

Today, **Agent jobs** is the intermediary between WhatAmICraft services (`Production job`, `Telegram bot`, and `Studio`) and OpenClaw, behind a closed catalog of tasks (copy generation, edit feedback, daily runs):

- **Subscription quota control:** queues work, limits concurrency, applies the configured model fallback chain, and exposes `quota_exhausted` as an explicit job state.
- **Owned job state & idempotency:** tracks `queued | running | done | failed | quota_exhausted` in a dedicated SQLite table instead of depending on OpenClaw’s internal schema, preventing duplicate runs.
- **Hybrid deployments:** a local worker can pull jobs from a hosted queue while OpenClaw runs locally, without opening inbound ports.

### Shared storage requirements

Studio and the Telegram bot run as separate processes and share the media files and publishing database. The bot reserves slots directly in the database. Moving either process requires preserving access to both stores.

Migration tests should verify that Studio can locate a previously approved test version and its reservation in an isolated environment with platform access disabled.

See [infrastructure](#infrastructure), [files and databases](storage.md) and [publishing rules](publishing.md).

## Infrastructure

The mini PC maintains the queue independently of the render worker. Bot availability alone does not indicate worker health. Connection examples use `MINIPC_USER` for the SSH account on the mini PC.

| Node | Responsibility | Observed state |
|---|---|---|
| Development machine | Edition, testing and manual in `~/Documents/WhatAmICraft` | Branch `dev`, Python 3.14.4, MkDocs 1.6.1 |
| `${MINIPC_USER}@192.168.0.106` | Control 24/7. Checkout `~/WhatAmICraft`, private data in the user's home | Debian 13, Python 3.13.5. Three active and enabled services. Studio listens in `127.0.0.1:8767` |
| `whatamicraft@192.168.0.202` | Lenovo IdeaPad Slim 3. Composites and encodes videos, intros and resource-intensive demos. | The SSH probe from the mini PC succeeded. The audit did not include a full render. |

### User services on the mini PC

| Unit | Execute | What is lost if it stops |
|---|---|---|
| `openclaw-gateway.service` | Existing Gateway, tasks and agents | Assisted execution and automations. Do not create a second gateway. |
| `whatamicraft-telegram.service` | `python3 -m whatamicraft.studio.telegram_bot run` | Menu, review messages, commands, regular update consultation. |
| `whatamicraft-studio.service` | `python3 -m whatamicraft.studio.server serve` | Local HTTP, publishing worker and metric update. |

Studio and the bot run as separate processes sharing files and SQLite, not as isolated API clients. The bot can also instantiate `Studio` to schedule posts. Both units use `deploy/runtime.sh` and `Restart=on-failure` with a five-second delay. Enabling a unit does not guarantee startup without a login. On the mini PC, run `loginctl show-user "$USER" -p Linger`.

### Connections and boundaries

- **Operator → Studio:** Studio accepts HTTP requests over loopback. Remote access uses an [SSH tunnel](interfaces.md#open-studio). MkDocs runs separately on port 8017.
- **Bot → Telegram:** Outgoing API and update survey. The set-up chat identifies the accepted origin. No need to post Studio on the LAN.
- **Agent → Generator:** local commands with JSON. ElevenLabs receives the script to synthesize the voice. Social providers receive the approved files; they do not intervene in the drawing.
- **Control → Lenovo:** SSH and rsync with control user credentials. The entire private library is not sent and a web service is not installed on Lenovo. Check which folders are synchronized before adding a secret to the tree.
- **OpenClaw → observability:** Read-only queries to the gateway base and execution records, which are not `social.sqlite3`.

### Remote rendering contract

`remote_render.py` interprets the configuration loaded by `deploy/runtime.sh`. In the time of the audit: configured host, relative repository `WhatAmICraft`, six workers, limit of 600 s and local replacement deactivated.

1. Verify SSH and synchronize `whatamicraft/` and `deploy/`. The node code is a **copy of implementation**. The synchronization of the package uses the deletion of leftovers.
2. Synchronizes the Edwin Arenas `bank/` and `intros/` directories when available, along with the required voice files. Production transfers directed takes with the job. Development also supports transferring a saved plan.
3. Run the generator with the remote reshipment off. Work uses `~/render-jobs/job-…/out`; the main repository is shared, experiments can use a work checkout within the job directory.
4. Bring the artifacts and then try to clean the remote directory. Do not use that directory as a backup. Two works that synchronize different versions against the same main copy can be interfered.

**If SSH fails** the directed workflow should not load the heavy render on the mini PC. The diagnosis begins in [Lenovo not responding](troubleshooting.md#lenovo-not-responding).

## Production vs. development

**Evidence of 17/12/2026.** Git, user units, processes, port of Studio, the two tasks enabled, the catalogue and the SSH probe were consulted. No publication or a billing call to Alex was tested. A disk file does not guarantee that a long-life Python process has recharged it.

| What's that? | Mini PC · production | Development machine |
|---|---|---|
| Branch and base | `feature/reels07-control` · `2a9af60`, a commitment ahead of its local remote reference | `dev` · `ec245eb` |
| State | Local motor changes, Studio, bot and tasks. `editorial.py` and `daily-prompt.txt` without follow-up | Wide Refactor, Code Loses, New Files and Unconfirmed Documentation |
| Engine | Flat modules in `whatamicraft/engine/`. Daily flow uses the quiz; the checkout retains previous adapters | `data`, `planning`, `script`, `formats`, `visual`, `sound`, `production` and `quality`. Standard are the only way to the generator. |
| Evidence | There are also tests next to the package | Separations in `tests/engine` and `tests/studio` |
| Daily creation | Agent → `editorial` → fact-script → directed voice → remote render | Same intention; goes through persistent attempts and render plan |
| Voice cache | Heired file names, metadata with `directed` and script directory on the directed route | `standard-timed.wav`, `standard-cues.json` and, upon resumption, `plan.json` plus `alex.wav` |
| Intermediate work | `TemporaryDirectory` for output of production. The editorial order is kept, not all steps | `attempts/<id>` and control points. It is not a migration of previous times |
| Review | Full video, scenes, approval in Telegram | Add review by section, history, library and review checks |
| Catalogue | 66 files loaded | 66 files loaded. Equal amount does not prove equal text, rules or scheme |

### Compatibility issues

- The Studio that is valid for inventory compares the rendered tab with the catalogue. Renaming a field or changing rules can invalidate a healthy MP4. Do not regenerate or migrate those published in block.
- The render client must send options that understand the copied engine to Lenovo. A new script file with old code can end up in voice and incompatible clues.
- The active task lives in OpenClaw. Changing `deploy/daily-prompt.txt` or `register-crons.sh` in Git does not by itself update the registered work. The reciprocal also is worth.
- The `pyproject.toml` version of the package does not include the status of the work directory, audio bank or prompts.

### Repeat the audit

Run separately on each checkout. The result of `status` includes new files; an empty diff does not reach.

```bash
git branch --show-current
git rev-parse HEAD
git status --short --untracked-files=all
git diff --stat
git diff --cached --stat
```

To distinguish the edited file from the loaded service, compare `WorkingDirectory`, `ExecMainStartTimestamp` and the date of the modified modules. See [checks](troubleshooting.md) and [risks and priorities](#risks-and-priorities).

## Risks and priorities

This order does not come from an automatic metric or an observed fall: **structural risks** visible in the code and in the configuration of the 17/12/2026. A high risk means that a common change can produce a wrong video, a duplicate publication or a loss difficult to rebuild.

!!! note "Scope"
    No reruns, publications, calls to suppliers, reinitiations or tests were carried out during the survey. **Proposal** are suggested decisions, not yet implemented.

### Risks by priority

| Priority | Risk | Evidence observed | Current mitigation / limit |
|---|---|---|---|
| High | **Two different and hand-edited trees** | Dev is in `dev` (`ec245eb`) with a large unconfirmed refactor. Production is in `feature/reels07-control` (`2a9af60`) with local changes and untracked files (`editorial.py`, `daily-prompt.txt`). | Git is not the effective source of what runs. A `pull` or a blind merger can break the contract to render or invalidate already published episode cards. |
| High | **The living configuration of OpenClaw is not in Git** | The tasks `whatamicraft-daily-video` and `whatamicraft-creative-lab` are recorded within OpenClaw. The daily prompt also exists as a file in `deploy/daily-prompt.txt`. | Edit the file does not update the recorded task; rerun `deploy/register-crons.sh` erases and recends both tasks. Models, schedules and promptts may differ from the repository. |
| High | **A single render node and a shared copy with erased** | The mini PC delegates to the Lenovo (`whatamicraft@192.168.0.202`, 6 workers, timeout 600 s, local fallback off). `remote_render.py` synchronizes `whatamicraft/` and `deploy/` with deletion of remaining files on a shared main repository. | If SSH fails, the directed production does not render. Two works with different versions can be stepped on the Lenovo. Remote copy is not backup or source of truth. |
| High | **TikTok: the interface text and actual delivery do not match** | The flow of Studio / Telegram speaks of draft and requests tray confirmation (`inbox`). Instead, `send_tiktok_draft` observed in dev and production sends `draft: False`, `privacyLevel: PUBLIC_TO_EVERYONE` and `publishNow: True`. | It was not tested against TikTok / Zernio. Until it was reviewed and corrected, **not to assume that TikTok remains as private draft**. It is the most urgent point before approving uploads to that network. |
| High | **Unconfirmed publications are not always reprehensible** | A transport error during `uploading`, `finishing` or `processing` leaves the post in `review` with unconfirmed delivery warning. The network may have received the file. | The reattempt requires checking account and destination, but the operator must check the actual profile before retrying. The base cannot know alone if the video was published. |
| Average | **The catalogue is a validation contract, not just data** | `inventory.validate` compares the file given with the current catalogue and requires `edition == 10` and Standard format. | Edit a tab, field or rule can invalidate a healthy MP4 in `ready/`. No automatic migration of pending items or published. |
| Average | **Two processes write the same state** | Studio and the Telegram bot are separate services. They share `social.sqlite3`, `telegram.json`, disk queues, `state.json` and file blocks. | There are WAL and `flock` blocks, but there is no single API or transactions covering files and base. Avoid manual editions and simultaneous actions on the same block. |
| Average | **Voice has cost and cache with inherited formats** | `voice_synth` consult the cache before synthesizing; it can call ElevenLabs if `allow_tts` is active. Dev and production use different cache names and metadata for directed takes. | Do not delete `narration/alex/` without backup. A change of voice code can reask for credits or leave orphan shots. |
| Average | **The backups exist, but there is no verified restoration** | `backup-daily-*` directories were observed in data and configuration copies of Telegram. No one was tried to restore or their full coverage was verified. | Unproven backup does not show recovery. [Support and recovery](recovery.md). |
| Average | **Private units and low-memory equipment** | The mini PC uses a runtime in `~/.local/opt/whatamicraft` and the profile of `runtime.sh`. The Lenovo concentrates the heavy render. | Reinstall system packages or force local render can break the environment or exhaust RAM. |
| Low | **Configuration privacy and login** | Documentation, routes, private IP and credentials files live in the same operating environment. | Do not publish this manual or paste tokens, `accounts.json`, `telegram.json` or `render.env` in messages or tickets. |

### Decisions before changing production

**Proposal not implemented:**

1. **Define a source of truth.** Choose if the next cut comes out of a clean `dev` commission or an integration branch created since production, with explicit review of the local changes of both machines. Do not make direct merge between the two trees.
2. **Freezing a picture of the current state.** Register code hashes, catalog, prompts, OpenClaw configuration and databases before any change. [Checks](#repeat-the-audit) and [Support](recovery.md).
3. **Isolate the OpenClaw configuration.** Versify the prompts and treat the discharge as a deployment with revision. Do not run `register-crons.sh` without authorization: it eliminates and recreates the jobs.
4. **Close the TikTok contract.** Review the publication code and documentation of Zernio / TikTok; decide whether the correct behavior is draft or direct publication and align text, statements and evidence.
5. **Write contract evidence for the dangerous edge.** card/catalog validation, remote synchronization, publication states and TikTok discrepancy. Unit tests do not cover the actual credentials or the network.
6. **Try a complete restoration in an isolated environment.** To define what is lost acceptably (e.g., recent metrics) and what is irreplaceable (published videos, voice-taking, account configuration).

### What to avoid

- Do not interpret active service as healthy flow: Studio and the bot may be active although OpenClaw, SSH or a network fail.
- Do not regenerate or move in block `published/` or `ready/` to normalize the catalogue.
- Do not retry a post in `review` without first reviewing the social network.
- Do not delete `attempts/`, `pending_review/`, `pending_scenes/`, `narration/alex/` or `fragment-library/` to release space without authorization and backup.
- Do not update code or production settings during a daily run or an ongoing upload.
