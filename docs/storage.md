# Files and databases

The operating state lives outside the repository in `~/.local/share/whatamicraft` of the mini PC (configurable with `WAC_DATA`). Configuration and credentials files are in the same data tree and are not versed. The code in Git does not by itself reconstruct the queue, the metrics, the voice-taking and the social accounts.

## Observed directories and files

| Route under the data directory | What it contains | Notes |
|---|---|---|
| `pending_review/<block>/` | Rented trio, `review.json`, `copy.json`, `contact-sheet.png`, `thumbnails/` | Candidates awaiting human approval |
| `pending_scenes/<slug>/` | `demo.mp4`, `scene.json` | Workshop scenes, clues and intros awaiting review, with `tests_ok`, branch, worktree and feedback |
| `ready/<block>/` | Approved video, cover and metadata | Ready for publishing; retained if any platform fails |
| `published/<block>/` | Trio archived | It moves when all the `live` networks are left |
| `rejected/<block>[-timestamp]/` | Threesome rejected and `rejection.json` | Operational paper; not delete without backup |
| `incoming/` | Temporary inventory transfers | Work directory with inventory lock |
| `editorial/<id>/` | `brief.json`, `script.json`, `started`, `lock` | Daily lane orders; order is over 60 min |
| `attempts/<id>/` | `state.json`, script, voice, reins and control points | **Dev**; persistent history by attempt |
| `attempts/` | Status of attempts | If there are no recoverable files from old, non-reusable versions |
| `narration/alex/` | WAV tomas and voice metadata for block/path directed | Cost-effective cache to replace; not delete without backup |
| `narration/elevenlabs.json` | ElevenLabs voice configuration | Secret; private permits |
| `intro-history.sqlite3` | Intro Recipes Decisions (`picks`, `forced`) | He uses it `intro_lab`. |
| `fragment-review.sqlite3` | Notes by block, review/hash, section, origin, status | **Dev**; feed tail by parts |
| `fragment-library/` | `versions/<block>/<sha>.json` and `sources/<hash>.zip` | **Dev**; manifests and sources archived by hash |
| `social.sqlite3` (+ `-wal`, `-shm`) | Accounts, posts, metric samples and flags | Status of publication and metrics |
| `telegram.json` | Bot token, chat, `slot_time`, `auto_schedule`, `max_pending`, `networks` | Secret; the scriptures keep back `telegram-previous-*` |
| `accounts.json` | Credentials and social networking configuration | Secret |
| `state.json` and `lock` | Status of the classic inventory and reserve lock | Not hand-edit |
| `backup-daily-*` | Daily copies observed | No verification of its content or restoration |
| `lab-worktrees/`, `lab-renders/`, `lab-output/` | Workshops, renders and exits from the workshop | Peristents; can occupy space |
| `alex/`, `whatamicraft/` | Data directories observed in the root | Review before assuming its content; do not delete it in blind |

The bot keeps its own state in `telegram-state.json` (offset of updates, messages sent, pending feedback and health services), protected by `.telegram-state.lock` and `.telegram-send.lock`. There are also Desktop/voice-only modes configurations; confirm in the code before moving them.

## `social.sqlite3`

The base is opened in WAL mode and is shared between Studio and the bot; the worker of Studio is the one that sends publications and metrics.

- `accounts(net PRIMARY KEY, uid, name, checked, error)`: network-verified account.
- `posts(key, net, phase, remote, due, published, updated, title, caption, uid, error, own, link, last_fetch)`: one row per block and network, primary key `(key, net)`. Single index at `(net, remote)` when `remote != ''`.
- `samples(key, net, stamp, source, metrics)`: JSON samples of metrics, source `api` or `manual`.
- `flags(name PRIMARY KEY, value)`: pause, heart beat, error, synchronization status, chosen edition/cover/creative, experiments and synchronization tokens.

## Concurrent access and writes

- **`social.sqlite3`:** WAL and transactions for reserves; the worker and endpoints use a lock in memory within Studio. Between different processes, the bot can read/write lags and reserves through its own instance of `Studio`; there is no global coordination beyond the base.
- **Review poles:** `review_queue` takes a `flock` per block (`pending_review/.<block>.lock`) and uses atomic replacement of `review.json`. `stage_video` writes in a temporary and moves it at the end. `fragment_review` uses `BEGIN IMMEDIATE` transactions.
- **Inventory:** `inventory.py` uses `lock` with `flock` and atomic replacement of `state.json`; the transfers first write in `incoming/` and rename when accepting.
- **Attempts (dev):** `attempts.py` uses `state.tmp` and atomic replacement plus attempt block.
- **Practical rule:** do not edit JSON or SQLite hp hot hp from another terminal. To consult, open in reading only; to change status, use Studio, Telegram or the functions of the code.

## Read-only queries

In the mini PC, without `sqlite3` installed necessarily, Python can be used in read-only mode. This example does not modify or block the base:

```bash
python3 - <<'PY'
import sqlite3
from pathlib import Path
p = Path.home() / '.local/share/whatamicraft' / 'social.sqlite3'
con = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
print('posts by phase:', con.execute(
    'SELECT phase, COUNT(*) FROM posts GROUP BY phase ORDER BY phase').fetchall())
print('paused:', con.execute(
    "SELECT value FROM flags WHERE name='paused'").fetchone())
print('accounts:', con.execute(
    'SELECT net, uid, name, error FROM accounts ORDER BY net').fetchall())
con.close()
PY
```

To check the disk queues:

```bash
python3 - <<'PY'
from pathlib import Path
d = Path.home() / '.local/share/whatamicraft'
for name in ('pending_review', 'pending_scenes', 'ready', 'published', 'rejected'):
    p = d / name
    print(name, sorted(x.name for x in p.iterdir() if x.is_dir() and not x.name.startswith('.')) if p.is_dir() else [])
PY
```

Do not print `accounts.json`, `telegram.json`, `narration/elevenlabs.json` or `flags` values containing creativities or tokens. Incident reports should use only counts, block IDs and states.
