# C1 · WhatAmICraft system context

**Who decides what goes live?** The Admin. WhatAmICraft produces English-language Minecraft quizzes and coordinates publishing. A finished render is not permission to publish.

[![The Admin and the external systems that interact with WhatAmICraft](assets/c1.svg)](assets/c1.svg)

**Reading the map:** yellow identifies the person, green marks the system under design, and gray identifies external services. Read each arrow as a sentence, not as a step in a timeline. Select the diagram to enlarge it.

## Follow one video

1. **Production.** OpenClaw starts the editorial workflow. When a new take is needed, WhatAmICraft requests Alex’s narration from ElevenLabs.
2. **Review.** The Admin receives a preview in Telegram and can request edits or approve that version. Studio and the bot belong to WhatAmICraft; Telegram itself is external.
3. **Distribution.** For enabled accounts, WhatAmICraft talks directly to YouTube and Meta. It uses Zernio for TikTok. A submitted video is not necessarily a confirmed publication.

## Where are the Lenovo and the database?

C1 shows who interacts with the system. C2 will open the green box to show applications and data stores. Physical machines belong in the [infrastructure guide](infraestructura.md).

**Design exercise:** if we moved Studio to AWS without changing any integrations, which arrow would change? None. The deployment would change, but the system’s relationship with the outside world would stay the same.

See [automation](agentes.md) and [publishing rules](publicacion.md).

## Update the diagram

Edit `architecture/workspace.dsl`, then run ` bash architecture/render.sh` from the repository root. Docker exports the model locally and Graphviz renders the SVG. Run ` mkdocs build --strict` to check the manual.
