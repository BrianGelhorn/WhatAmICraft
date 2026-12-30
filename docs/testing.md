# Testing and documentation

Unitary testing and static audit are the safety net for changing the engine and Studio, but **do not replace** a controlled test against the Lenovo, social suppliers, OpenClaw or a restoration. During this survey, the suite was not executed or network calls made.

## Current test suite (dev)

The repository separates the tests from the code:

- `tests/engine/`: catalogue and data of Minecraft, composition, difficulty, quiz, rhythm, covers, animation, textures, remats, plan contract, SFX library and engine.
- `tests/studio/`: activity, architecture, inventory, server, Telegram, queues, attempts, fragments, intros, voice, copy, render remote, roadmap and architectural contract.

At the time of the audit, a static count finds 27 test files and 210 methods `def test_`. **That number is not an implementation result**; the actual number of cases may vary with subtests or local changes. Do not use old-run figures as a certification of the current state.

Managers documented in the repository:

```bash
# Full suite
python3 -m unittest discover -s tests -t .

# Engine or Studio only
python3 -m unittest discover -s tests/engine
python3 -m unittest discover -s tests/studio

# Static boundary audit
python3 whatamicraft/studio/architecture.py
```

The data guide also uses `pytest` for a subset:

```bash
python3 -m pytest -q tests/engine/test_block_catalog.py \
  tests/engine/test_minecraft_data.py tests/engine/test_difficulty.py
```

Run these tests write caches (`__pycache__`, `.pytest_cache`) and can touch temporary files; it should not modify production or publish. However, run them on the development checkout, not on the production without authorization.

## Architecture audit

`whatamicraft/studio/architecture.py` analyzes the AST of `engine/` regardless of the engine or read credentials. It classifies modules by role and mark undue crosses: clues importing visuals/sound/Cairo, image importing ElevenLabs, assembly importing composer, engine importing Studio / network. Compare against `architecture_baseline.json`; the historical cycles of the baseline are known and do not block, but any new finding must be investigated. `tests/studio/test_architecture_contract.py` turns that rule into test.

The Studio Architecture view provides the same analysis and isolated simulations. Production renders and tests require authorization.

## What the tests cover and what they miss

| Covered by unit / static tests | Not covered by the suite |
|---|---|
| Data rules and validation of data sheets | Real render in the Lenovo and wall times |
| Rhythm, texts and cue structure | Permissions and actual assessed contributions of Instagram / Facebook / YouTube / TikTok |
| Composition of layers and contract of plans | Effective behaviour of Zernio / TikTok (including discrepancy of draft/public) |
| Inventory, queues, locks and trio validation | Real backups restoration and recovery after light cut |
| Publication routes with double and state | Two simultaneous real runs against the same remote render |
| Bot, callbacks and local server | Tasks recorded in OpenClaw, live models and prompts |
| Static architecture and regressions of imports | Real publication and reconciliation of metrics in each network |

Tests using temporary and double-file suppliers do not need real credentials; any evidence that could generate a heavy render or call a supplier should be reviewed before it is executed.

## Manual tests that require authorization

**Proposal for a checklist, not implemented:**

1. **Local draft delivery** in a disposable directory outside inventory. Use `--voice off` to avoid synthesis charges. Confirm that `verify.py` passes and inspect the contact sheet.
2. **Remote render** of a test block with `remote_render`, checking SSH, synchronization, return transfer and remote cleaning.
3. **Inventory** in an isolated `WAC_DATA` directory: stage, approve without scheduling, reject and validate that an existing pending item is not stepped on.
4. **Publication** only with test accounts or in a sandbox environment; never as proof in the actual accounts without explicit approval.
5. **OpenClaw** in an isolated test task, with agreed model and limits, without touching the actual tasks.
6. **Backup and restoration** complete in a separate environment, including `integrity_check` verification and Studio / bot boot with restored data.
7. **Reboot of services and mini-PC** in an approved window, checking queue recovery and boot notice of the bot.

## Documentation with MkDocs

The manual uses MkDocs 1.6.1 with Read the Docs theme, search, tables, admonitions and strict validation of links and anchors. It is configured to write the site in `local/mkdocs/site` (ignored by Git) and serve in `127.0.0.1:8017`. In addition, the Local Study serves the site already compiled in `http://127.0.0.1:8767/docs/` and shows the link **Manual** on the navigation bar when the dashboard is raised in local:

```bash
# Local builds require Node.js 24 and LikeC4
npm install -g likec4@1.62.0
python3 -m pip install -r requirements-docs.txt

# Validate and build the local site
mkdocs build --strict

# Serve on loopback only for local review
mkdocs serve --dev-addr 127.0.0.1:8017
```

Alternatively, run the single MkDocs container with LikeC4 included:

```bash
docker compose up -d --build
docker compose run --rm mkdocs build --strict
```

Edit `architecture/whatamicraft.c4` to update the diagrams. MkDocs watches this
file and generates a local LikeC4 web component on build. Select WhatAmICraft in
C1 to open C2. The diagram is read-only and needs no separate server.

`mkdocs build --strict` fails if a navigation page is missing, if a relative link does not exist, if an anchor does not match or if there is an unrecognized link. The site contains private routes and IP: do not publish it on the Internet or upload `local/mkdocs/site` to a public service.

When adding or changing pages:

- Maintain the separation between **Production observed**, **Dev** and **Proposal**.
- Update the time of the audit date and do not present old data as a live monitor.
- Check internal links after renaming titles, because the anchors change with the text.
- Do not include tokens, keys, configuration catches or `accounts.json`, `telegram.json` or `render.env` content.
