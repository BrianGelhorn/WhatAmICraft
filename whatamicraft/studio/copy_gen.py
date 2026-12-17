"""AI-powered spoiler-free dynamic titles, descriptions, and hashtags for WhatAmICraft videos.

Generates fresh English titles and social descriptions per video via OpenClaw (zero extra API keys),
with strict spoiler checks, anti-repetition against recent uploads, 1 automatic correction retry,
and a varied deterministic fallback if OpenClaw is unavailable.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inventory

DEFAULT_MODEL = 'openai/gpt-6-luna'
_STOP_WORDS = {
    'block', 'blocks', 'the', 'and', 'for', 'with', 'from', 'of', 'in', 'on', 'at', 'to', 'a', 'an', 'minecraft',
}
_HASHTAG_RE = re.compile(r'#[A-Za-z0-9_]{2,40}')

_FAMILY_HOOKS = {
    'fire': [
        'Only 5% of Minecraft players guess this fiery block in 3 clues',
        'Can you name this Nether-heat Minecraft block before clue 3?',
        'Guess this blazing Minecraft block from 3 clues',
        'This scorching Minecraft block tricks most players on clue 1',
    ],
    'water': [
        'Can you guess this underwater Minecraft block in 3 clues?',
        'Only true Minecraft pros name this ocean block by clue 2',
        '3 clues to guess this water-reacting Minecraft block',
        'Most players miss this aquatic Minecraft block until clue 3',
    ],
    'ice': [
        'Can you guess this frozen Minecraft block in 3 clues?',
        'Only veteran Minecraft players guess this slippery block fast',
        'Name this icy Minecraft block before the timer runs out',
        '3 frosty clues — how fast do you spot this Minecraft block?',
    ],
    'slime': [
        'Can you guess this bouncy Minecraft block in 3 clues?',
        'This sticky Minecraft block fools most players — 3 clues',
        'Name this springy Minecraft block before clue 3',
        '3 clues to guess this squishy Minecraft block',
    ],
    'redstone': [
        'Only Redstone pros guess this Minecraft block in 3 clues',
        'Can you name this signal-powered Minecraft block in 3 clues?',
        '3 clues to guess this classic Redstone block in Minecraft',
        'Real engineers spot this powered Minecraft block by clue 2',
    ],
    'ore': [
        'Can you guess this rare Minecraft ore block in 3 clues?',
        'Only hardcore miners name this Minecraft block by clue 2',
        '3 clues to identify this underground Minecraft block',
        'Deep-cave veterans guess this Minecraft block before clue 3',
    ],
    'nature': [
        'Can you guess this Overworld Minecraft block in 3 clues?',
        '3 quick clues to guess this natural Minecraft block',
        'Only real Minecraft fans name this block before clue 3',
        'You walk past this Minecraft block all the time — 3 clues',
    ],
}
_GENERIC_HOOKS = [
    'Can you guess this Minecraft block in 3 clues?',
    'Only 1% of Minecraft players get this block on clue 1',
    '3 clues — how fast can you name this Minecraft block?',
    'Bet you cannot guess this Minecraft block before clue 3',
    'Think you know Minecraft? Guess this block in 3 clues',
    'Most Minecraft players need all 3 clues for this block',
]
_FALLBACK_OPENERS = [
    'Three quick visual clues and one tricky Minecraft block.',
    'Clue 1 is a trap — wait for clue 2 before locking your answer.',
    'Test your Minecraft survival instincts before the final reveal.',
    'Every real crafter has seen this block, yet half miss it on clue 1.',
    'Pause before the countdown ends if you already cracked it.',
    'How fast does your Minecraft brain recognize this mechanic?',
]
_FALLBACK_CTAS = [
    'Drop 1, 2, or 3 in the comments for the clue that gave it away!',
    'Be honest: did you nail it on clue 1 or wait for the reveal?',
    'Comment the clue number where it finally clicked for you.',
    'Score yourself: clue 1 = pro, clue 2 = solid, clue 3 = close call!',
    'Tell me which block should be in tomorrow’s 3-clue quiz.',
    'Did you guess it before the timer hit zero? Let me know below!',
]
_FALLBACK_TAG_POOLS = [
    ['#shorts', '#minecraft', '#minecraftquiz', '#guesstheblock', '#whatamicraft'],
    ['#shorts', '#minecraft', '#minecraftshorts', '#minecrafttrivia', '#whatamicraft'],
    ['#shorts', '#minecraft', '#guesstheblock', '#minecraftfacts', '#mcyt'],
    ['#shorts', '#minecraft', '#minecraftquiz', '#gaming', '#whatamicraft'],
    ['#shorts', '#minecraft', '#minecraftchallenge', '#minecraftshorts', '#whatamicraft'],
]

_NETWORK_TAG_MAP = {
    'youtube': {
        '#reels': '#shorts',
        '#fbreels': '#shorts',
        '#facebookreels': '#shorts',
        '#igreels': '#shorts',
        '#instagramreels': '#shorts',
        '#tiktok': '#shorts',
        '#fyp': '#shorts',
        '#foryou': '#shorts',
        '#foryoupage': '#shorts',
        '#minecraftreels': '#minecraftshorts',
        '#minecrafttiktok': '#minecraftshorts',
    },
    'facebook': {
        '#shorts': '#reels',
        '#youtubeshorts': '#reels',
        '#ytshorts': '#reels',
        '#igreels': '#reels',
        '#instagramreels': '#reels',
        '#tiktok': '#reels',
        '#fyp': '#reels',
        '#foryou': '#reels',
        '#foryoupage': '#reels',
        '#minecraftshorts': '#minecraftreels',
        '#minecrafttiktok': '#minecraftreels',
        '#mcyt': '#minecraftgaming',
    },
    'instagram': {
        '#shorts': '#reels',
        '#youtubeshorts': '#reels',
        '#ytshorts': '#reels',
        '#fbreels': '#reels',
        '#facebookreels': '#reels',
        '#tiktok': '#reels',
        '#fyp': '#reels',
        '#foryou': '#reels',
        '#foryoupage': '#reels',
        '#minecraftshorts': '#minecraftreels',
        '#minecrafttiktok': '#minecraftreels',
        '#mcyt': '#minecraftcommunity',
    },
    'tiktok': {
        '#shorts': '#fyp',
        '#youtubeshorts': '#fyp',
        '#ytshorts': '#fyp',
        '#reels': '#fyp',
        '#fbreels': '#fyp',
        '#facebookreels': '#fyp',
        '#igreels': '#fyp',
        '#instagramreels': '#fyp',
        '#minecraftshorts': '#minecrafttiktok',
        '#minecraftreels': '#minecrafttiktok',
        '#mcyt': '#minecraftgaming',
    },
}
_NETWORK_NATIVE_TAGS = {
    'youtube': {'#shorts', '#youtubeshorts', '#minecraftshorts'},
    'facebook': {'#reels', '#facebookreels', '#fbreels', '#minecraftreels'},
    'instagram': {'#reels', '#instagramreels', '#igreels', '#minecraftreels'},
    'tiktok': {'#fyp', '#foryou', '#foryoupage', '#tiktok', '#minecrafttiktok'},
}
_NETWORK_DEFAULT_TAG = {
    'youtube': '#shorts',
    'facebook': '#reels',
    'instagram': '#reels',
    'tiktok': '#fyp',
}


def adapt_caption_for_network(caption: str, net: str) -> str:
    """Adapt platform-specific hashtags in a caption for the target social network (idempotent)."""
    text = str(caption or '')
    target = str(net or '').strip().lower()
    if not text or target not in _NETWORK_TAG_MAP:
        return text
    if not _HASHTAG_RE.search(text):
        return text

    tag_map = _NETWORK_TAG_MAP[target]
    native_tags = _NETWORK_NATIVE_TAGS[target]
    default_tag = _NETWORK_DEFAULT_TAG[target]

    def _map_tag(raw_tag: str) -> str:
        return tag_map.get(raw_tag.lower(), raw_tag)

    lines = text.splitlines()
    # Find last non-empty line to check if it's a dedicated hashtag footer
    last_idx = next((i for i in range(len(lines) - 1, -1, -1) if lines[i].strip()), -1)
    has_tag_footer = False
    if last_idx >= 0:
        tokens = lines[last_idx].strip().split()
        has_tag_footer = bool(tokens) and all(_HASHTAG_RE.fullmatch(tok) for tok in tokens)

    # Map inline hashtags in all non-footer lines
    for i, line in enumerate(lines):
        if has_tag_footer and i == last_idx:
            continue
        lines[i] = _HASHTAG_RE.sub(lambda m: _map_tag(m.group(0)), line)

    if has_tag_footer:
        mapped: list[str] = []
        seen: set[str] = set()
        for tok in lines[last_idx].strip().split():
            new_tok = _map_tag(tok)
            low = new_tok.lower()
            if low not in seen:
                seen.add(low)
                mapped.append(new_tok)
        all_tags_low = {t.lower() for line in lines[:last_idx] for t in _HASHTAG_RE.findall(line)} | seen
        if all_tags_low.isdisjoint(native_tags):
            mapped.insert(0, default_tag)
        lines[last_idx] = ' '.join(mapped)

    return '\n'.join(lines)


def openclaw_cmd() -> list[str] | None:
    node = Path('/srv/minecraft-videos/openclaw/runtime/node')
    entry = Path('/srv/minecraft-videos/openclaw/runtime/node_modules/openclaw/dist/index.js')
    if node.is_file() and entry.is_file():
        return [str(node), str(entry)]
    cli = shutil.which('openclaw')
    return [cli] if cli else None


def forbidden_words(key: str, card: dict | None = None) -> list[str]:
    """Return lowercase words/phrases that would spoil the secret block name."""
    raw_terms = [str(key or '').replace('_', ' ').strip().lower()]
    if isinstance(card, dict):
        for field in ('name', 'answer', 'title', 'id'):
            val = card.get(field)
            if isinstance(val, str) and val.strip():
                raw_terms.append(val.replace('_', ' ').strip().lower())
    out: list[str] = []
    seen: set[str] = set()
    for term in raw_terms:
        if not term:
            continue
        compact = re.sub(r'[^a-z0-9]+', '', term)
        if len(compact) >= 4 and compact not in _STOP_WORDS and compact not in seen:
            seen.add(compact)
            out.append(compact)
        for w in re.findall(r'[a-z0-9]+', term):
            if len(w) >= 3 and w not in _STOP_WORDS and w not in seen:
                seen.add(w)
                out.append(w)
    return out


def _contains_spoiler(text: str, forbidden: list[str]) -> str | None:
    low = str(text or '').lower()
    # Check both whole-word matches and inside hashtags / squashed identifiers
    tokens = set(re.findall(r'[a-z0-9]+', low))
    tags = [t[1:].lower() for t in _HASHTAG_RE.findall(low)]
    for word in forbidden:
        if word in tokens:
            return word
        if len(word) >= 4:
            if any(word in tag for tag in tags):
                return word
            if re.search(rf'\b{re.escape(word)}s?\b', low):
                return word
    return None


def _first_line(text: str) -> str:
    for line in str(text or '').splitlines():
        s = re.sub(r'\s+', ' ', line).strip().lower()
        if s and not s.startswith('#'):
            return s
    return ''


def recent_copy(data_dir: Path, *, exclude_key: str = '', limit: int = 15) -> list[dict]:
    """Collect recent titles and descriptions from SQLite posts, pending_review, and ready."""
    root = Path(data_dir)
    records: list[tuple[int, dict]] = []
    seen_keys: set[str] = set()

    # 1. SQLite posts (newest first)
    db_path = root / 'social.sqlite3'
    if db_path.is_file():
        try:
            con = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True, timeout=2)
            try:
                rows = con.execute(
                    "SELECT key, title, caption, MAX(COALESCE(published, updated, due, 0)) AS ts "
                    "FROM posts WHERE title != '' OR caption != '' "
                    "GROUP BY key ORDER BY ts DESC LIMIT ?",
                    (limit * 2,),
                ).fetchall()
                for k, t, c, ts in rows:
                    k_str = str(k or '')
                    if not k_str or k_str == exclude_key or k_str in seen_keys:
                        continue
                    seen_keys.add(k_str)
                    records.append((int(ts or 0), {'key': k_str, 'title': str(t or '').strip(), 'caption': str(c or '').strip()}))
            finally:
                con.close()
        except (sqlite3.Error, OSError):
            pass

    # 2. Pending review & ready copy.json / review.json
    for state in ('pending_review', 'ready'):
        folder = root / state
        if not folder.is_dir():
            continue
        for item in folder.iterdir():
            if not item.is_dir() or item.name.startswith('.') or item.name == exclude_key or item.name in seen_keys:
                continue
            for fname in ('copy.json', 'review.json'):
                fp = item / fname
                if not fp.is_file():
                    continue
                try:
                    data = json.loads(fp.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                t = str(data.get('title') or '').strip()
                c = str(data.get('caption') or data.get('description') or '').strip()
                if t or c:
                    seen_keys.add(item.name)
                    ts = int(data.get('copy_generated_at') or data.get('staged_at') or fp.stat().st_mtime)
                    records.append((ts, {'key': item.name, 'title': t, 'caption': c}))
                    break

    records.sort(key=lambda pair: pair[0], reverse=True)
    return [r for _, r in records[:limit]]


def _clean_text(text: str, *, single_line: bool = False) -> str:
    s = str(text or '').replace('\r\n', '\n').strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'", '«'):
        s = s[1:-1].strip()
    if single_line:
        s = re.sub(r'\s+', ' ', s).strip()
    else:
        s = re.sub(r'\n{3,}', '\n\n', s).strip()
    return s


def validate_copy(
    key: str,
    title: str,
    caption: str,
    *,
    card: dict | None = None,
    recent: list[dict] | None = None,
) -> tuple[bool, str]:
    """Validate spoiler safety, length limits, hashtag presence, and non-repetition."""
    t = _clean_text(title, single_line=True)
    c = _clean_text(caption, single_line=False)
    if not (12 <= len(t) <= 98):
        return False, f'Título fuera de rango ({len(t)} caracteres; debe tener 12–98).'
    if not (40 <= len(c) <= 1800):
        return False, f'Descripción fuera de rango ({len(c)} caracteres; debe tener 40–1800).'

    forb = forbidden_words(key, card)
    leak_t = _contains_spoiler(t, forb)
    if leak_t:
        return False, f'El título contiene un spoiler del bloque secreto ("{leak_t}").'
    leak_c = _contains_spoiler(c, forb)
    if leak_c:
        return False, f'La descripción contiene un spoiler del bloque secreto ("{leak_c}").'

    tags = _HASHTAG_RE.findall(c)
    if len(tags) < 3:
        return False, 'La descripción necesita al menos 3 hashtags relevantes (#minecraft, #minecraftquiz, etc.).'

    recent = recent or []
    used_titles = {str(r.get('title') or '').strip().lower() for r in recent if r.get('title')}
    if t.lower() in used_titles:
        return False, 'El título repite exactamente uno ya usado recientemente.'
    used_openers = {_first_line(r.get('caption') or '') for r in recent if r.get('caption')}
    used_openers.discard('')
    my_opener = _first_line(c)
    if my_opener and my_opener in used_openers:
        return False, 'La primera línea de la descripción repite una ya usada recientemente.'

    return True, ''


def fallback_copy(
    key: str,
    card: dict | None = None,
    info: dict | None = None,
    *,
    recent: list[dict] | None = None,
    recent_titles: set[str] | None = None,
) -> tuple[str, str]:
    """Spoiler-free varied title and dynamic description fallback (no network required)."""
    card = card or {}
    info = info or {}
    recent = list(recent or [])
    shots = ' '.join(str(x) for x in (info.get('shots') or []))
    family = str(card.get('family') or '').lower()
    if any(w in shots or w in family for w in ('fire', 'lava', 'heat', 'magma', 'nether')):
        bucket = _FAMILY_HOOKS['fire']
    elif any(w in shots or w in family for w in ('bubble', 'water', 'flood', 'soak', 'ocean')):
        bucket = _FAMILY_HOOKS['water']
    elif any(w in shots or w in family for w in ('ice', 'boat', 'frost', 'cold')):
        bucket = _FAMILY_HOOKS['ice']
    elif any(w in shots or w in family for w in ('bounce', 'sticky', 'jelly', 'honey', 'slime')):
        bucket = _FAMILY_HOOKS['slime']
    elif any(w in shots or w in family for w in ('signal', 'current', 'redstone', 'piston', 'power')):
        bucket = _FAMILY_HOOKS['redstone']
    elif any(w in shots or w in family for w in ('ore', 'smelt', 'gem', 'mine', 'mineral')):
        bucket = _FAMILY_HOOKS['ore']
    elif any(w in shots or w in family for w in ('grow', 'garden', 'plant', 'wood', 'leaf')):
        bucket = _FAMILY_HOOKS['nature']
    else:
        bucket = _GENERIC_HOOKS

    used_t = {str(t).strip().lower() for t in (recent_titles or ()) if t}
    used_t.update(str(r.get('title') or '').strip().lower() for r in recent if r.get('title'))
    used_openers = {_first_line(r.get('caption') or '') for r in recent if r.get('caption')}

    forb = forbidden_words(key, card)
    seed = int(hashlib.sha256(key.encode('utf-8')).hexdigest()[:8], 16)
    candidates = list(bucket) + [h for h in _GENERIC_HOOKS if h not in bucket]
    start = seed % len(bucket)
    ordered = candidates[start:] + candidates[:start]
    safe_titles = [c for c in ordered if not _contains_spoiler(c, forb)] or _GENERIC_HOOKS
    title = next((c for c in safe_titles if c.strip().lower() not in used_t), safe_titles[0])[:98]

    # Pick varied opener + CTA + hashtag pool
    openers = _FALLBACK_OPENERS[seed % len(_FALLBACK_OPENERS):] + _FALLBACK_OPENERS[:seed % len(_FALLBACK_OPENERS)]
    opener = next((o for o in openers if o.lower() not in used_openers and not _contains_spoiler(o, forb)), openers[0])
    cta = _FALLBACK_CTAS[(seed >> 3) % len(_FALLBACK_CTAS)]
    difficulty = str((card.get('funnel') or {}).get('difficulty') or '').strip()
    diff_bit = f'Difficulty: {difficulty}. ' if difficulty else ''
    tags = _FALLBACK_TAG_POOLS[(seed >> 6) % len(_FALLBACK_TAG_POOLS)]
    caption = f'{diff_bit}{opener}\n{cta}\n\n{" ".join(tags)}'
    return title, caption


def _build_ai_prompt(
    key: str,
    card: dict,
    info: dict,
    recent: list[dict],
    *,
    retry_reason: str = '',
) -> str:
    clues = [str(c.get('caption') or '').strip() for c in (card.get('clues') or []) if isinstance(c, dict) and c.get('caption')]
    lines = [str(x).strip() for x in (info.get('lines') or []) if str(x).strip()]
    shots = [str(x).strip() for x in (info.get('shots') or []) if str(x).strip()]
    difficulty = str((card.get('funnel') or {}).get('difficulty') or '').strip() or 'medium'
    family = str(card.get('family') or '').strip() or 'overworld'
    epilogue = str(info.get('epilogue_id') or '').strip()
    forb = forbidden_words(key, card)

    recent_titles = [r['title'] for r in recent if r.get('title')][:10]
    recent_openers = [_first_line(r.get('caption') or '') for r in recent if _first_line(r.get('caption') or '')][:8]

    ctx = {
        'difficulty': difficulty,
        'family': family,
        'epilogue_theme': epilogue,
        'clue_captions': clues[:3],
        'spoken_lines': lines[:4],
        'visual_shots': shots[:4],
        'forbidden_spoiler_words': forb,
        'recent_titles_do_not_repeat': recent_titles,
        'recent_description_openers_do_not_repeat': recent_openers,
    }
    retry_block = (
        f'\nPREVIOUS ATTEMPT FAILED VALIDATION: {retry_reason}\nFix that exact issue completely.\n'
        if retry_reason else ''
    )
    return (
        'You write high-retention English metadata for WhatAmICraft ("Guess the Minecraft block in 3 clues" '
        'YouTube Shorts, Instagram Reels, TikTok, Facebook Reels).\n'
        'DO NOT call any tools. Reply ONLY with a single raw JSON object with exact keys "title" and "description".\n\n'
        'Strict rules:\n'
        '1. Language: natural, punchy English.\n'
        '2. ZERO SPOILERS: NEVER include any word from forbidden_spoiler_words (or singular/plural/hashtag variants) in title OR description.\n'
        '3. Title: 35-85 chars, single line, scroll-stopping curiosity hook tailored to the clues/mechanics/difficulty. '
        'Must feel distinct from recent_titles_do_not_repeat (vary angle: veteran test, clue-1 trap, mechanic tease, speed challenge, etc.).\n'
        '4. Description: 2-3 short lively lines + blank line + 4-5 rotated hashtags (always include #minecraft plus Minecraft/quiz/gaming tags; Studio adapts platform tags automatically for YouTube Shorts, Facebook Reels, Instagram Reels, and TikTok; NEVER include spoiler tags). '
        'Tie line 1 to the vibe/clues without giving away the answer; make line 2 a fresh engagement question/CTA '
        'that does NOT repeat recent_description_openers_do_not_repeat.\n'
        '5. Output ONLY valid JSON: {"title": "...", "description": "..."}\n'
        f'{retry_block}\n'
        f'Context JSON:\n{json.dumps(ctx, ensure_ascii=False, indent=2)}'
    )


def _extract_json_object(text: str) -> dict | None:
    s = str(text or '').strip()
    if not s:
        return None
    # Strip markdown code fences if present
    fenced = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', s, re.DOTALL)
    if fenced:
        s = fenced.group(1).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    start = s.find('{')
    end = s.rfind('}')
    if start >= 0 and end > start:
        try:
            obj = json.loads(s[start:end + 1])
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    return None


def _extract_agent_reply(stdout: str) -> str:
    raw = str(stdout or '').strip()
    if not raw:
        return ''
    try:
        parsed = json.loads(raw)
    except ValueError:
        return raw
    if not isinstance(parsed, dict):
        return ''
    result = parsed.get('result') or {}
    payloads = result.get('payloads') or []
    for p in payloads:
        if isinstance(p, dict) and p.get('text'):
            return str(p['text'])
    meta = result.get('meta') or {}
    for field in ('finalAssistantVisibleText', 'finalAssistantRawText'):
        if meta.get(field):
            return str(meta[field])
    return ''


def generate_ai_copy(
    key: str,
    card: dict | None,
    info: dict | None,
    data_dir: Path,
    *,
    model: str = DEFAULT_MODEL,
    timeout: int = 150,
    allow_ai: bool = True,
    runner=None,
) -> dict:
    """Generate dynamic spoiler-free English title & description via OpenClaw, with safe fallback."""
    card = card or {}
    info = info or {}
    recent = recent_copy(Path(data_dir), exclude_key=key, limit=12)
    fallback_reason = ''

    if allow_ai:
        cmd_base = openclaw_cmd() if runner is None else ['openclaw']
        if cmd_base is None:
            fallback_reason = 'OpenClaw CLI no disponible en este equipo.'
        else:
            retry_reason = ''
            for attempt in range(1, 3):
                prompt = _build_ai_prompt(key, card, info, recent, retry_reason=retry_reason)
                sid = f'wac-copy-{key}-{int(time.time())}-{attempt}'
                try:
                    if runner is not None:
                        reply_text = str(runner(prompt, sid, model, timeout) or '')
                    else:
                        proc = subprocess.run(
                            [*cmd_base, 'agent', '--agent', 'coordinator', '--session-id', sid,
                             '--model', model, '--thinking', 'off', '--timeout', str(timeout),
                             '--json', '--message', prompt],
                            capture_output=True, text=True, timeout=timeout + 25, check=False,
                        )
                        if proc.returncode != 0:
                            err = (proc.stderr or proc.stdout or '').strip()[-240:]
                            fallback_reason = f'openclaw agent salió con código {proc.returncode}: {err}'
                            break
                        reply_text = _extract_agent_reply(proc.stdout)
                except (OSError, subprocess.SubprocessError) as exc:
                    fallback_reason = f'Error invocando OpenClaw: {exc}'
                    break

                obj = _extract_json_object(reply_text)
                if not obj:
                    retry_reason = 'Reply was not a valid JSON object with "title" and "description".'
                    fallback_reason = retry_reason
                    continue

                title = _clean_text(obj.get('title') or '', single_line=True)
                caption = _clean_text(obj.get('description') or obj.get('caption') or '', single_line=False)
                ok, reason = validate_copy(key, title, caption, card=card, recent=recent)
                if ok:
                    return {
                        'title': title,
                        'caption': caption,
                        'copy_source': f'ai:{model}',
                        'copy_generated_at': int(time.time()),
                        'attempts': attempt,
                    }
                retry_reason = reason
                fallback_reason = reason
    else:
        fallback_reason = 'IA desactivada (--no-ai-copy).'

    fb_title, fb_caption = fallback_copy(key, card, info, recent=recent)
    return {
        'title': fb_title,
        'caption': fb_caption,
        'copy_source': 'fallback',
        'copy_generated_at': int(time.time()),
        'fallback_reason': fallback_reason,
    }


def load_video_copy(folder: Path) -> dict:
    """Read saved title/caption metadata from copy.json or review.json inside a block folder."""
    folder = Path(folder)
    for fname in ('copy.json', 'review.json'):
        fp = folder / fname
        if not fp.is_file():
            continue
        try:
            data = json.loads(fp.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        t = _clean_text(data.get('title') or '', single_line=True)
        c = _clean_text(data.get('caption') or data.get('description') or '', single_line=False)
        if t and c:
            return {
                'title': t,
                'caption': c,
                'copy_source': str(data.get('copy_source') or 'saved'),
                'copy_generated_at': int(data.get('copy_generated_at') or 0),
            }
    return {}


def save_video_copy(
    data_dir: Path,
    key: str,
    title: str,
    caption: str,
    *,
    source: str = 'ai',
    card: dict | None = None,
    validate: bool = True,
) -> dict:
    """Validate and persist dynamic title + description into pending_review/<key> or ready/<key>."""
    if not re.fullmatch(r'[a-z0-9_-]{1,64}', str(key or '')):
        raise ValueError('Identificador de bloque inválido.')
    root = Path(data_dir)
    if card is None:
        try:
            card = inventory.catalog().get(key, {})
        except Exception:
            card = {}
    t = _clean_text(title, single_line=True)
    c = _clean_text(caption, single_line=False)
    if validate:
        recent = recent_copy(root, exclude_key=key, limit=12)
        ok, reason = validate_copy(key, t, c, card=card, recent=recent)
        if not ok:
            raise ValueError(reason)

    target_dir = None
    for state in ('pending_review', 'ready'):
        cand = root / state / key
        if cand.is_dir():
            target_dir = cand
            break
    if target_dir is None:
        raise ValueError(f'No se encontró la carpeta de {key} en pending_review/ ni en ready/.')

    payload = {
        'key': key,
        'title': t,
        'caption': c,
        'copy_source': str(source or 'ai'),
        'copy_generated_at': int(time.time()),
    }
    (target_dir / 'copy.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    review_path = target_dir / 'review.json'
    if review_path.is_file():
        try:
            rec = json.loads(review_path.read_text(encoding='utf-8'))
            if isinstance(rec, dict):
                rec['title'] = t
                rec['caption'] = c
                rec['copy_source'] = payload['copy_source']
                rec['copy_generated_at'] = payload['copy_generated_at']
                review_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        except (OSError, ValueError):
            pass
    return payload


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Generar o guardar títulos y descripciones dinámicas con IA')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_gen = sub.add_parser('generate', help='Genera copy dinámico con IA y lo guarda para un bloque')
    p_gen.add_argument('--data', default=str(inventory.DATA))
    p_gen.add_argument('--key', required=True)
    p_gen.add_argument('--model', default=DEFAULT_MODEL)
    p_gen.add_argument('--no-save', action='store_true')

    p_save = sub.add_parser('save', help='Valida y guarda título + descripción dinámica para un bloque')
    p_save.add_argument('--data', default=str(inventory.DATA))
    p_save.add_argument('--key', required=True)
    p_save.add_argument('--title', required=True)
    p_save.add_argument('--caption', required=True)
    p_save.add_argument('--source', default=f'ai:{DEFAULT_MODEL}')

    args = parser.parse_args(argv)
    data_dir = Path(args.data)
    cards = inventory.catalog()

    if args.cmd == 'save':
        saved = save_video_copy(
            data_dir, args.key, args.title, args.caption,
            source=args.source, card=cards.get(args.key, {}), validate=True,
        )
        print(json.dumps(saved, ensure_ascii=False, indent=2))
        return 0

    card = cards.get(args.key, {})
    info = {}
    for state in ('pending_review', 'ready'):
        folder = data_dir / state / args.key
        if folder.is_dir():
            meta_path = inventory.paths(folder, args.key)[0]
            if meta_path.is_file():
                try:
                    info = json.loads(meta_path.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    info = {}
            break
    result = generate_ai_copy(args.key, card, info, data_dir, model=args.model, allow_ai=True)
    if not args.no_save:
        try:
            save_video_copy(
                data_dir, args.key, result['title'], result['caption'],
                source=result['copy_source'], card=card, validate=False,
            )
        except ValueError:
            pass
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
