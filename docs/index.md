# WhatAmICraft · Technical manual

[Explore the interactive architecture](architecture.md)

**December 17, 2026 snapshot · Internal use only.** This guide describes the observed installation and the development tree. It is not a live monitor. It includes private addresses and paths. Do not publish it online.

WhatAmICraft creates vertical quizzes in English. An agent writes clues based on Minecraft facts, Alex narrates them, and the Standard engine renders and mixes the episode. **A successful run produces a candidate, not a published video.**

<div class="wac-map">
<div class="primary"><strong>01 · The mini PC coordinates production</strong>Telegram and the scheduler trigger the same daily OpenClaw job to prepare the episode card, script and narration.</div>
<div><strong>02 · The Lenovo renders</strong>It receives code and inputs over SSH and returns the video, cover and metadata. It never decides what to publish.</div>
<div><strong>03 · Studio tracks progress</strong>The mini PC stores files, review decisions, per-platform reservations and metrics.</div>
<div class="gate"><strong>04 · The Admin decides</strong>In Telegram, approve and schedule, save to inventory, request changes or reject. Each platform confirms its own result.</div>
</div>

## Documentation by topic

| Topic | References |
|---|---|
| Deployment status | [Version comparison](architecture.md#production-vs-development) and [priority risks](architecture.md#risks-and-priorities) |
| Host availability | [Infrastructure](architecture.md#infrastructure) and [troubleshooting by symptom](troubleshooting.md) |
| Repeated clues | [Script and staging](engine.md), [data](data.md) and [creative direction](automation.md) |
| Resuming a production attempt | [Production workflow](production.md) and [attempt history in development](fragments.md) |
| Delivery status and duplicate posts | [Platform states](publishing.md) and [read-only queries](storage.md) |
| System updates and recovery | [Deployment](deployment.md), [recovery](recovery.md) and [testing](testing.md) |

!!! warning "The repository is not the deployed installation"
    The mini PC and the development machine use different working trees. Both had local changes at the time of the snapshot. Attempt history and per-part review were under development and were not observed in the running service.

## Reading this manual

**Production** describes the mini PC or its configuration at the time of the snapshot. **Development** refers to the local tree, including uncommitted files. **Proposal** marks a pending decision, not an available feature. Diagnostic commands do not start renders or schedule posts. Instructions that change the system are listed separately.
