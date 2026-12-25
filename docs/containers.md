# C2 · Containers

**What runs inside WhatAmICraft?** The green box in [C1](contexto.md) expands into five applications and two shared data stores. The dashed line marks the system boundary, not a physical machine. A C4 container does not have to run in Docker.

<div class="c4-embed">
  <iframe src="assets/structurizr/index.html?diagram=C2&amp;introduction=false" title="WhatAmICraft C2 · Containers" allow="fullscreen" loading="lazy"></iframe>
</div>
<div class="c4-embed-bar">
  <span>Interactive Structurizr view · zoom, pan, or inspect relationships</span>
  <a href="assets/structurizr/index.html?diagram=C2&amp;introduction=false" target="_blank" rel="noopener">Open full screen ↗</a>
</div>

<div class="c1-key" role="group" aria-label="Diagram legend">
  <span><svg aria-hidden="true" width="20" height="26" viewBox="0 0 20 26" fill="none" stroke="#915700" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10" cy="5" r="3.6" fill="#ffdf91"/><path d="M10 9V17 M3 15L10 11L17 15 M4 24L10 17L16 24"/></svg>Person</span>
  <span><i aria-hidden="true" class="c1-core"></i>Application</span>
  <span><i aria-hidden="true" class="c2-store"></i>Data store</span>
  <span><i aria-hidden="true" class="c1-external"></i>External service</span>
  <span><b aria-hidden="true">→</b>Interaction</span>
</div>

## What if the Admin requests changes?

The bot handles **two different decisions**. A request for edits starts a review cycle. Only approval can schedule a post.

1. **Capture the request.** The bot saves the feedback against the exact video revision shown in Telegram. For example: “Keep the voice, but slow down the second clue.”
2. **Queue a correction.** The bot enqueues an edit task in **Agent jobs**, which manages concurrency, subscription quota fallbacks, and job state before running OpenClaw. The agent can update the copy alone or stage a revised video for review. The original stays intact while the agent works.
3. **Review again.** The bot returns the result to Telegram. A revised video needs its own approval. If the edit fails, the request can be retried or discarded. Neither action reserves a publishing slot.

**Architecture implication:** moving the bot means preserving access to review files and the correction workflow, not just the publishing database. An edit request needs a revision ID, a way to track progress and a way to return the result to the Admin.

## What happens when the Admin approves a video?

1. **Telegram delivers the decision.** The bot checks the reviewed version and moves the approved files from `pending_review/` to `ready/`. With scheduling enabled, it reserves eligible platform slots in `social.sqlite3`.
2. **Studio picks up the reservation.** Its publishing worker reads the approved media and submits it when due. The worker runs inside Studio, not as a separate service.
3. **Each platform reports its own result.** Studio records the outcome in SQLite. YouTube and Meta receive direct uploads. Zernio handles TikTok delivery. Submission alone does not prove a post is live.

## What produced the preview?

OpenClaw starts the editorial workflow. The production job reuses cached Alex takes or requests new ones from ElevenLabs. It sends work to the render worker over SSH and retrieves the video, cover and metadata. The production job stages the result for human review. The render worker cannot approve it.

This view focuses on the production, revision and approval paths. It omits optional triggers, retries and diagnostics. The production job is a command that runs to completion, not a permanent server. The remote worker also runs on demand. The bot can reuse production code in its own process.

## What does Agent jobs do?

**Agent jobs** is the intermediary between WhatAmICraft services (`Production job`, `Telegram bot`, and `Studio`) and OpenClaw, behind a closed catalog of tasks (copy generation, edit feedback, daily runs):

- **Subscription quota control:** queues work, limits concurrency, applies the configured model fallback chain, and exposes `quota_exhausted` as an explicit job state.
- **Owned job state & idempotency:** tracks `queued | running | done | failed | quota_exhausted` in our own SQLite table instead of depending on OpenClaw’s internal schema, preventing duplicate runs.
- **Hybrid cloud path:** starts as a Python module + SQLite table; later, if Studio moves to AWS while OpenClaw stays at home using local subscription logins, a local worker pulls jobs from the cloud queue without opening inbound ports.

## What would moving Studio to AWS change?

**Moving Studio alone would break the handoff** unless it retained access to both shared stores. The bot and Studio are separate processes, but both use the same files and publishing database. The bot can reserve a slot without sending Studio an HTTP request. Moving only the MP4 files would leave the schedule behind.

A useful migration test: approve a test candidate in an isolated environment, then verify that Studio can find both the matching video revision and its reservation without contacting a social platform.

See [infrastructure](infraestructura.md), [files and databases](persistencia.md) and [publishing rules](publicacion.md).
