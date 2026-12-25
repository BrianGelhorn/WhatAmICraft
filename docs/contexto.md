# C1 · WhatAmICraft system context

**Who decides what goes live?** The Admin. WhatAmICraft produces English-language Minecraft quizzes and coordinates publishing. A finished render is not permission to publish.

<div class="c4-embed">
  <iframe src="assets/structurizr/index.html?diagram=C1&amp;introduction=false" title="WhatAmICraft C1 · System context" allow="fullscreen" loading="lazy"></iframe>
</div>
<div class="c4-embed-bar">
  <span>Interactive Structurizr view · double-click <strong>WhatAmICraft</strong> to zoom into C2</span>
  <a href="assets/structurizr/index.html?diagram=C1&amp;introduction=false" target="_blank" rel="noopener">Open full screen ↗</a>
</div>

<div class="c1-key" role="group" aria-label="Diagram legend">
  <span><svg aria-hidden="true" width="20" height="26" viewBox="0 0 20 26" fill="none" stroke="#915700" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10" cy="5" r="3.6" fill="#ffdf91"/><path d="M10 9V17 M3 15L10 11L17 15 M4 24L10 17L16 24"/></svg>Person</span>
  <span><i aria-hidden="true" class="c1-core"></i>System in focus</span>
  <span><i aria-hidden="true" class="c1-external"></i>External service</span>
  <span><b aria-hidden="true">→</b>Interaction</span>
</div>


## Follow one video

1. **Production.** OpenClaw starts the editorial workflow. When a new take is needed, WhatAmICraft requests Alex’s narration from ElevenLabs.
2. **Review.** The Admin receives a preview in Telegram and can request edits or approve that version. Studio and the bot belong to WhatAmICraft; Telegram itself is external.
3. **Distribution.** For enabled accounts, WhatAmICraft talks directly to YouTube and Meta. It uses Zernio for TikTok. A submitted video is not necessarily a confirmed publication.

## Where are the Lenovo and the database?

C1 shows who interacts with the system. [C2](containers.md) opens the green box to show applications and data stores. Physical machines belong in the [infrastructure guide](infraestructura.md).

**Design exercise:** if we moved Studio to AWS without changing any integrations, which arrow would change? None. The deployment would change, but the system’s relationship with the outside world would stay the same.

See [automation](agentes.md) and [publishing rules](publicacion.md).

## Update the diagram

Edit `architecture/workspace.dsl`, then run `bash architecture/render.sh` from the repository root. Docker exports the model locally and Python renders the fixed-grid SVG. Run `mkdocs build --strict` to check the manual.
