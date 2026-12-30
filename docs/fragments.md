# Standard: fragment review

In Studio, open **Posts → Review by part** and select a pending video and segment. In Telegram, choose **Review by part**, select a segment and reply to the bot. If timing data is missing, the full video appears. The hook covers up to the first 1.5 seconds of the intro. The outro includes the score prompt and payoff. Cover and copy are editorial items, not MP4 segments.

Notes in `fragment-review.sqlite3` are keyed by block and MP4 SHA-256. The bot must be running to group outstanding notes on its next cycle. Notes do not transfer to another render. Check the previous version before requesting edits again. Only Telegram approval authorizes scheduling.

## Code and playback

Keep the `.source.zip` file alongside the three output files. It contains the engine source and rules used for the render, excluding voices, textures, secrets and audio. Nothing runs or unpacks automatically. Review stores the archive and manifest under the data directory:

- `fragment-library/sources/<source_hash>.zip`
- `fragment-library/versions/<block>/<mp4_sha256>.json`

Manifests record the timing, action, action row and motion program. Each generation chooses a new seed. To adjust one part, preserve the previous `--variation`, intro, payoff and voice take. Supply `expected_revision` to `stage_video` when replacing a pending candidate. A seed controls staging, not binary identity.

## Reuse in another block

Example using a previous video manifest and a new episode card:

```python
import json
from whatamicraft.engine.formats.formats import compile_quiz

parts = json.loads(manifest.read_text())['fragments']
(frame, audio), meta = compile_quiz(card, reuse={'clue2': parts['clue1']})
```

Reuse copies motion, direction and intensity. The target card determines the action. Text, textures, audio and block properties never transfer. Register specific scenes as functions parameterized by action. If a verified clue lacks a renderer, the engine animates the text instead of inventing Minecraft behavior. Request a new demonstration by fragment and validate it with two compatible blocks.

## History and ideas

In Studio, open **Posts → History and ideas**. In Telegram, use `/historial`. Creating an idea suggests three catalog clues without rendering. Notes provide editorial context; edit the English clues to change the narration. Continue queues the attempt for Telegram. Pause removes a job that has not started. Trash is reversible and does not delete posts, candidates or shared code.

The `auto_produce` workflow stores each attempt under `attempts/<id>` in the data directory. Atomic state replacement and a system lock prevent duplicate execution. Interrupted attempts pause. Scripts, narration, intros, variants and renders survive Studio restarts. Older attempts without recoverable files have no resume point.

- If rendering fails, restart from the saved script and audio, not a partial frame.
- If title generation or delivery fails, keep the render.
- Editing clues invalidates the take and later stages. Corrected narration stays separate from the shared cache.
- Changing the intro or cover repeats the render, not narration. After submission, request changes by fragment.
- Resume from the CLI with `python3 -m whatamicraft.studio.auto_produce --resume ID`. History never publishes or schedules videos.
