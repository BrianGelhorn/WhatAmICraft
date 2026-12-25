# From request to video

Both the scheduled OpenClaw job and manual Telegram requests use the same pipeline. Every successful run ends in **human review**, never automatic publication.

## End-to-end workflow

Follow the request from its trigger to the review decision. Smaller labels identify the command, model or file behind each step.

<div class="wac-flow">
<svg viewBox="0 0 980 1876" role="img" aria-labelledby="flow-title flow-desc" xmlns="http://www.w3.org/2000/svg" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif">
  <title id="flow-title">How WhatAmICraft makes a video</title>
  <desc id="flow-desc">Daily and manual triggers, queue limits, writing and fallback models, voice cache, remote rendering, social copy, Telegram review and the final human decision.</desc>
  < defs >
    <marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0 L10 5 L0 10 z" fill="#006d60"/>
    </marker>
    <marker id="arrow-warn" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0 L10 5 L0 10 z" fill="#a36a00"/>
    </marker>
  </defs>


  <rect x="80" y="20" width="880" height="68" rx="11" fill="#112d37"/>
  <text x="520" y="47" text-anchor="middle" fill="#ffffff" font-size="17" font-weight="700">How WhatAmICraft makes a video</text>
  <text x="520" y="69" text-anchor="middle" fill="#83e1cc" font-size="12.5">December 17, 2026 · AI models by step · production never authorizes publication</text>
  <line x1="380" y1="88" x2="380" y2="110" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="80" y="112" width="600" height="86" rx="11" fill="#112d37"/>
  <text x="104" y="136" fill="#83e1cc" font-size="11.5" font-weight="700" letter-spacing="1">TRIGGERS</text>
  <text x="104" y="157" fill="#ffffff" font-size="13.5">1. Daily job at 10:00 ART (OpenClaw)</text>
  <text x="104" y="176" fill="#ffffff" font-size="13.5">2. Manual request: /generar [block] or the Telegram menu</text>
  <line x1="380" y1="198" x2="380" y2="220" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="80" y="222" width="600" height="128" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="246" fill="#112d37" font-size="14.5" font-weight="700">1 · Editorial brief: a temporary work order</text>
  <text x="104" y="267" fill="#112d37" font-size="13">The system selects an unused block and provides three verified facts.</text>
  <text x="104" y="287" fill="#112d37" font-size="13">This authorizes script writing only. It is neither a script nor approval.</text>
  <text x="104" y="307" fill="#526c75" font-size="11.5" font-weight="700">NO AI · deterministic selection and pending queue limit</text>
  <text x="104" y="326" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">editorial brief → ID + editorial/&lt;id&gt;/brief.json · valid for 60 min</text>
  <line x1="380" y1="350" x2="380" y2="370" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  < polygon points = "380.372 540.420 380.468 220,420" film = "# fff6dc" stroke = "# d4b25f" stroke-width = "1.5" / >
  <text x="380" y="412" text-anchor="middle" fill="#5b4300" font-size="13.5" font-weight="700">Are 3 videos</text>
  <text x="380" y="430" text-anchor="middle" fill="#5b4300" font-size="13.5" font-weight="700">awaiting review?</text>
  <text x="380" y="447" text-anchor="middle" fill="#7a5c10" font-size="10.5">max_pending (production: 3)</text>


  <line x1="540" y1="420" x2="708" y2="420" stroke="#a36a00" stroke-width="2" stroke-dasharray="6 4" marker-end="url(#arrow-warn)"/>
  <rect x="710" y="372" width="250" height="96" rx="11" fill="#fff6dc" stroke="#ebdbad"/>
  <text x="730" y="396" fill="#5b4300" font-size="13.5" font-weight="700">YES → STOP</text>
  <text x="730" y="417" fill="#5b4300" font-size="12.5">No video generated</text>
  <text x="730" y="436" fill="#5b4300" font-size="12">Returns skipped_max_pending</text>
  <text x="730" y="454" fill="#7a5c10" font-size="11.5">No narration or rendering</text>


  <text x="392" y="485" fill="#006d60" font-size="12" font-weight="700">No</text>
  <line x1="380" y1="468" x2="380" y2="488" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="80" y="490" width="600" height="196" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="514" fill="#112d37" font-size="14.5" font-weight="700">2 · Script: three clues from the agent</text>
  <text x="104" y="535" fill="#112d37" font-size="13">The agent writes one English clue per fact,</text>
  <text x="104" y="554" fill="#112d37" font-size="13">from the hardest (3 points) to the easiest (1 point).</text>
  <text x="104" y="573" fill="#112d37" font-size="13">Checks cover length, spoilers, repetition and pacing.</text>
  <text x="104" y="596" fill="#006d60" font-size="11.5" font-weight="700">AI · 1) openai/gpt-6.3-astra → writes all three clues</text>
  <text x="104" y="614" fill="#006d60" font-size="11.5" font-weight="700">On failure → 2) acp-antigravity/gemini-4-neon (high reasoning)</text>
  <text x="104" y="632" fill="#8a5a00" font-size="11.5" font-weight="700">If both fail → 3) opencode/deepseek-v4.1-flash-free (max reasoning)</text>
  <rect x="100" y="643" width="560" height="22" rx="5" fill="#fff6dc" stroke="#ebdbad"/>
  <text x="110" y="659" fill="#5b4300" font-size="11.5" font-weight="700">⚠ If model 3 runs, explicitly report the use of DeepSeek/OpenCode</text>
  <text x="104" y="678" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">editorial check ID → editorial produce ID (once only)</text>


  <rect x="710" y="486" width="250" height="200" rx="11" fill="#eef4fb" stroke="#cddcef"/>
  <text x="730" y="510" fill="#1d3a5f" font-size="13.5" font-weight="700">Script models</text>
  <text x="730" y="530" fill="#1d3a5f" font-size="11">• 1) openai/gpt-6.3-astra</text>
  <text x="730" y="546" fill="#1d3a5f" font-size="11">• 2) acp-antigravity/gemini-4-neon</text>
  <text x="730" y="561" fill="#1d3a5f" font-size="11">  (high reasoning)</text>
  <text x="730" y="577" fill="#1d3a5f" font-size="11">• 3) opencode/</text>
  <text x="730" y="592" fill="#1d3a5f" font-size="11">  deepseek-v4.1-flash-free</text>
  <text x="730" y="607" fill="#1d3a5f" font-size="11">  (maximum reasoning)</text>
  <text x="730" y="626" fill="#8a5a00" font-size="10.8" font-weight="700">⚠ If model 3 runs:</text>
  <text x="730" y="641" fill="#8a5a00" font-size="10.8" font-weight="700">report it explicitly.</text>
  <text x="730" y="660" fill="#1d3a5f" font-size="11">• Voice: ElevenLabs eleven_v4</text>
  <text x="730" y="674" fill="#1d3a5f" font-size="11">  (Alex) · cache misses only</text>


  <rect x="80" y="714" width="880" height="410" rx="11" fill="#f7fbfa" stroke="#cfe1db"/>
  <text x="104" y="740" fill="#112d37" font-size="14.5" font-weight="700">3 · Alex’s narration</text>
  <line x1="380" y1="686" x2="380" y2="768" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  < polygon points = "380,772 530,814 380,856 230,814" film = "# fff6dc" stroke = "# d4b25f" stroke-width = "1.5" / >
  <text x="380" y="810" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">Is the take</text>
  <text x="380" y="828" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">cached locally?</text>


  <text x="543" y="806" fill="#006d60" font-size="12" font-weight="700">Yes</text>
  <line x1="530" y1="814" x2="576" y2="814" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <rect x="580" y="774" width="350" height="80" rx="11" fill="#eef7f4" stroke="#cde3dc"/>
  <text x="600" y="798" fill="#112d37" font-size="13.5" font-weight="700">YES → reuse the cached take</text>
  <text x="600" y="818" fill="#112d37" font-size="12.5">Local cache · no cost</text>
  <text x="600" y="836" fill="#526c75" font-size="11.5">No voice AI or ElevenLabs call</text>


  <text x="392" y="876" fill="#006d60" font-size="12" font-weight="700">No</text>
  <line x1="380" y1="856" x2="380" y2="894" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  < polygon points = "380,898 530,940 380,982 230,940" film = "# fff6dc" stroke = "# d4b25f" stroke-width = "1.5" / >
  <text x="380" y="936" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">Is allow_tts</text>
  <text x="380" y="954" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">enabled?</text>


  <text x="543" y="932" fill="#006d60" font-size="12" font-weight="700">Yes</text>
  <line x1="530" y1="940" x2="576" y2="940" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <rect x="580" y="892" width="350" height="96" rx="11" fill="#eef7f4" stroke="#cde3dc"/>
  <text x="600" y="916" fill="#112d37" font-size="13.5" font-weight="700">YES → request narration</text>
  <text x="600" y="935" fill="#006d60" font-size="11.5" font-weight="700">Voice AI · ElevenLabs eleven_v4 (Alex)</text>
  <text x="600" y="953" fill="#112d37" font-size="12.5">Synthesis consumes credits</text>
  <text x="600" y="970" fill="#526c75" font-size="11.5">Save the take to the local cache</text>


  <text x="392" y="1002" fill="#006d60" font-size="12" font-weight="700">No</text>
  <line x1="380" y1="982" x2="380" y2="1010" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <rect x="210" y="1012" width="340" height="58" rx="11" fill="#fff6dc" stroke="#ebdbad"/>
  <text x="380" y="1035" text-anchor="middle" fill="#5b4300" font-size="13.5" font-weight="700">NO → no narration</text>
  <text x="380" y="1054" text-anchor="middle" fill="#7a5c10" font-size="11.5">No voice AI · instrumental mix</text>

  <text x="600" y="1030" fill="#526c75" font-size="11.5">All three paths converge</text>
  <text x="600" y="1046" fill="#526c75" font-size="11.5">at the rendering stage.</text>


  <line x1="930" y1="814" x2="944" y2="814" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="930" y1="940" x2="944" y2="940" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="380" y1="1070" x2="380" y2="1097" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="946" y1="814" x2="946" y2="1100" stroke="#006d60" stroke-width="2"/>
  <line x1="946" y1="1100" x2="382" y2="1100" stroke="#006d60" stroke-width="2"/>
  < circle cx = "946" cy = "1100" r = "3.5" film = "# 006d60" / >
  < circle cx = "380" cy = "1100" r = "3.5" film = "# 006d60" / >
  <line x1="380" y1="1100" x2="380" y2="1148" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="80" y="1150" width="600" height="136" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1174" fill="#112d37" font-size="14.5" font-weight="700">4 · Video rendering</text>
  <text x="104" y="1195" fill="#112d37" font-size="13">Assemble the selected intro, payoff, cover and variant.</text>
  <text x="104" y="1214" fill="#112d37" font-size="13">The mini PC sends the job to the Lenovo over SSH</text>
  <text x="104" y="1233" fill="#112d37" font-size="13">and receives the video, cover and episode card.</text>
  <text x="104" y="1253" fill="#526c75" font-size="11.5" font-weight="700">NO AI · deterministic offline engine (Cairo + FFmpeg) on the Lenovo</text>
  <text x="104" y="1273" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">Output: .mp4 + .png + .json · dev adds .source.zip and a contact sheet</text>
  <line x1="380" y1="1286" x2="380" y2="1308" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="710" y="1152" width="250" height="110" rx="11" fill="#eef7f4" stroke="#cde3dc"/>
  <text x="730" y="1176" fill="#112d37" font-size="13.5" font-weight="700">Lenovo rendering</text>
  <text x="730" y="1197" fill="#112d37" font-size="12">If the Lenovo is offline,</text>
  <text x="730" y="1216" fill="#112d37" font-size="12">rendering fails. Local</text>
  <text x="730" y="1235" fill="#112d37" font-size="12">fallback is disabled (0).</text>
  <text x="730" y="1248" fill="#526c75" font-size="11.5">Nothing is published on failure.</text>


  <rect x="80" y="1310" width="600" height="134" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1334" fill="#112d37" font-size="14.5" font-weight="700">5 · Social title and description</text>
  <text x="104" y="1355" fill="#112d37" font-size="13">Write spoiler-free copy without repeating recent posts.</text>
  <text x="104" y="1374" fill="#112d37" font-size="13">If AI fails, use fallback text. The video is already complete.</text>
  <text x="104" y="1394" fill="#006d60" font-size="11.5" font-weight="700">AI · daily agent: openai/gpt-6.3-astra → title and description</text>
  <text x="104" y="1412" fill="#006d60" font-size="11.5">Direct copy_gen: openai/gpt-6-luna · deterministic fallback on failure</text>
  <text x="104" y="1431" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">copy_gen save → copy.json</text>
  <line x1="380" y1="1444" x2="380" y2="1466" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="80" y="1468" width="600" height="124" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1492" fill="#112d37" font-size="14.5" font-weight="700">6 · Review queue (NOT published)</text>
  <text x="104" y="1513" fill="#112d37" font-size="13">Store the video, fingerprint (SHA-256) and metadata privately.</text>
  <text x="104" y="1532" fill="#112d37" font-size="13">Mark the block as used to prevent duplicate generation.</text>
  <text x="104" y="1552" fill="#526c75" font-size="11.5" font-weight="700">NO AI · deterministic storage, hashing and block tracking</text>
  <text x="104" y="1572" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">pending_review/&lt;block&gt;/ + review.json</text>
  <line x1="380" y1="1592" x2="380" y2="1614" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="80" y="1616" width="600" height="118" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1640" fill="#112d37" font-size="14.5" font-weight="700">7 · Telegram notification</text>
  <text x="104" y="1661" fill="#112d37" font-size="13">The bot sends the video and review buttons to the Admin:</text>
  <text x="104" y="1680" fill="#112d37" font-size="13">approve, save to inventory, reject, request edits or regenerate.</text>
  <text x="104" y="1700" fill="#526c75" font-size="11.5" font-weight="700">NO AI · the bot only sends messages and buttons</text>
  <text x="104" y="1720" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">telegram_bot send-pending</text>
  <line x1="380" y1="1734" x2="380" y2="1756" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>


  <rect x="80" y="1758" width="600" height="80" rx="40" fill="#006d60"/>
  <text x="380" y="1783" text-anchor="middle" fill="#ffffff" font-size="14.5" font-weight="700">8 · Human decision</text>
  <text x="380" y="1803" text-anchor="middle" fill="#ffffff" font-size="12.5">The Admin reviews the video. No scheduling or posting before approval.</text>
  <text x="380" y="1821" text-anchor="middle" fill="#d8f3ec" font-size="11.5">No AI decision · see “Review and publishing” for delivery rules</text>


  <rect x="710" y="1468" width="250" height="164" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="730" y="1492" fill="#112d37" font-size="13.5" font-weight="700">Automatic safeguards</text>
  <text x="730" y="1513" fill="#112d37" font-size="12">• Queue limit: 3 pending videos</text>
  <text x="730" y="1532" fill="#112d37" font-size="12">• Never reuse a block</text>
  <text x="730" y="1551" fill="#112d37" font-size="12">• Run each request only once</text>
  <text x="730" y="1570" fill="#112d37" font-size="12">• Keep catalog cards intact</text>
  <text x="730" y="1589" fill="#112d37" font-size="12">• Validate before approval</text>
  <text x="730" y="1608" fill="#112d37" font-size="12">• No agent approves or posts</text>
  <text x="730" y="1622" fill="#526c75" font-size="10.5">See the table below</text>
</svg>
</div>

<p class="wac-flow-note">Diagram of the observed flow in production at 17/12/2026. The ID of < code > editorial brief</code> is a temporary order: < code > editorial produces</code> it rejects if more than 60 minutes have passed from < code > brief.json</code> (< code > created</code>) or if the < code > started mark already exists</code>. The block and video are not defeated. The approval is described in < a href = "publication.html" > Review and publication</a>.</p>

## What can stop production?

| Control | Where it works | What it prevents |
|---|---|---|
| `max_pending` (production: 3) | `editorial.brief`, `editorial.run` and `auto_produce` | Accumulate videos without reviewing and spend voice/render more |
| Block already used | `used_blocks()` looks at active attempts, `pending_review`, `ready`, `published`, `rejected` and `posts` | Repeat one block on another lane |
| Single order | File `started` and lock in `editorial/<id>` | Run twice the same `produce` |
| Manual selection | `.daily-selection` with maturity of 600 s | Mix a manual order with the scheduled run |
| No automatic publication | The daily prompt prohibits approval, scheduling and publication; the agent only sends for review | A mistake of the agent to publish |
| Inventory Validation | `inventory.validate` before and before `ready/` | Publish an incomplete MP4, with old tab or out of Standard |

## Production vs. development

- **Production** it keeps the editorial order and the result in `pending_review/`, but the heavy intermediate work can live in a temporary. No one observed in the active service the trial history screen or the review by parts that are in dev.
- **Dev** adds `attempts/<id>` with persistent state, stage retry and a resumption CLI: `python3 -m whatamicraft.studio.auto_produce --resume ID`. This does not automatically migrate the production times. [History and fragments (dev)](fragmentos.md).

## Files produced by a run

In local data (`~/.local/share/whatamicraft`, or `WAC_DATA`):

- `pending_review/<block>/`: `WhatAmICraft-<block>.json`, `.png`, `.mp4`, `review.json`, `contact-sheet.png`, `copy.json` and, if applicable, `thumbnails/`.
- `ready/<block>/`: the trio moved when approved; it is the publication tail and the inventory backup file.
- `published/<block>/`: final file when all registered networks were `live` and the block was removed.
- `rejected/<block>[-timestamp]/`: pending item discarded with `rejection.json` and motive if added.
- `editorial/<id>/`: order, accepted script and start mark.
- `attempts/<id>/` (dev): state of the attempt, script, voices, renders and point of control.

## Troubleshooting a run

Without starting another run:

- Look at the pending tail and those rejected in Studio or with consultations of [Persistence](persistencia.md).
- Check the Studio service or OpenClaw gateway log according to where it was fired.
- If the remote render failed, start with [Lenovo not responding](incidentes.md#lenovo-not-responding).
- If `editorial brief` returns `skipped_max_pending`, solve the pending items first; do not force `--force` without human decision.
- If the block already exists in `pending_review`, do not step on it with `stage_video`: use the review control or `expected_revision` as appropriate.
