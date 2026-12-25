# Production vs. development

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

## Compatibility issues

- The Studio that is valid for inventory compares the rendered tab with the catalogue. Renaming a field or changing rules can invalidate a healthy MP4. Do not regenerate or migrate those published in block.
- The render client must send options that understand the copied engine to Lenovo. A new script file with old code can end up in voice and incompatible clues.
- The active task lives in OpenClaw. Changing `deploy/daily-prompt.txt` or `register-crons.sh` in Git does not by itself update the registered work. The reciprocal also is worth.
- The `pyproject.toml` version of the package does not include the status of the work directory, audio bank or prompts.

## Repeat the audit

Run separately on each checkout. The result of `status` includes new files; an empty diff does not reach.

```bash
git branch --show-current
git rev-parse HEAD
git status --short --untracked-files=all
git diff --stat
git diff --cached --stat
```

To distinguish the edited file from the loaded service, compare `WorkingDirectory`, `ExecMainStartTimestamp` and the date of the modified modules. [checks](incidentes.md)Before I proposed a unification, I read [risks and priorities](estabilidad.md).
