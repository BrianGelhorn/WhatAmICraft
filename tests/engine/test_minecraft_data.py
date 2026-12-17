"""Test with local facts, negative mutations, version upgrades & all automatic renderers."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
from copy import deepcopy
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from zipfile import ZipFile

from whatamicraft.engine.data.minecraft_data import (
    Index,
    MANIFEST_URL,
    RELEASE_RE,
    SCHEMA,
    extract,
    is_newer,
    latest_release,
    read,
    summary,
    sync_latest,
    write_atomic,
)
import whatamicraft.engine.planning.composer as composer
from whatamicraft.engine.planning.composer import automatic, check_manual, compose
from whatamicraft.engine.planning.difficulty import check as check_difficulty
from whatamicraft.engine.generate import load_cards, select
import whatamicraft.engine.script.script_writer as script_writer
from whatamicraft.engine.formats.studio import compile_episode
from whatamicraft.engine.sound.sound_cues import events
import whatamicraft.engine.data.block_catalog as block_catalog
from whatamicraft.engine.data.block_catalog import catalog


def build_synthetic_jar(
    base_data,
    new_version,
    *,
    extra_blocks=(),
    extra_items=(),
    extra_block_tags=None,
    extra_recipes=None,
    drop_blocks=(),
    drop_block_tags=(),
    drop_item_tags=(),
    rename_block_tags=None,
    feature_prefix='data/minecraft/worldgen/feature/',
    ore_schema='flat',
):
    """Build a valid Minecraft client JAR from base_data with optional additions or breaking mutations."""
    buf = io.BytesIO()
    dropped_b = set(drop_blocks)
    blocks = sorted((set(base_data['blocks']) - dropped_b) | set(extra_blocks))
    items = sorted(set(base_data['items']) | set(extra_items) | set(extra_blocks))
    block_tags = deepcopy(base_data['block_tags'])
    for tag in drop_block_tags:
        block_tags.pop(tag, None)
    for old_tag, new_tag in (rename_block_tags or {}).items():
        if old_tag in block_tags:
            block_tags[new_tag] = block_tags.pop(old_tag)
    for tag, members in (extra_block_tags or {}).items():
        block_tags[tag] = sorted(set(block_tags.get(tag, [])) | set(members))
    item_tags = deepcopy(base_data['item_tags'])
    for tag in drop_item_tags:
        item_tags.pop(tag, None)

    with ZipFile(buf, 'w') as z:
        z.writestr('version.json', json.dumps({'id': new_version}))
        for b in blocks:
            z.writestr(f'assets/minecraft/blockstates/{b}.json', '{}')
        for it in items:
            z.writestr(f'assets/minecraft/items/{it}.json', '{}')
        for tag, vals in block_tags.items():
            z.writestr(f'data/minecraft/tags/block/{tag}.json', json.dumps({'values': [f'minecraft:{v}' for v in vals]}))
        for tag, vals in item_tags.items():
            z.writestr(f'data/minecraft/tags/item/{tag}.json', json.dumps({'values': [f'minecraft:{v}' for v in vals]}))
        for rid, rec in base_data['recipes'].items():
            m = rec['method']
            if m == 'crafting_shaped':
                w = rec['width']
                slots = rec['slots']
                key_map, pat_chars, nxt = {}, [], 65
                for sl in slots:
                    if not sl:
                        pat_chars.append(' ')
                    else:
                        tok = tuple(sl)
                        if tok not in key_map:
                            key_map[tok] = chr(nxt); nxt += 1
                        pat_chars.append(key_map[tok])
                pattern = [''.join(pat_chars[i:i + w]) for i in range(0, len(pat_chars), w)]
                keys = {ch: [f'#{x[1:]}' if x.startswith('#') else f'minecraft:{x}' for x in tok] for tok, ch in key_map.items()}
                raw_rec = {'type': f'minecraft:{m}', 'pattern': pattern, 'key': keys,
                           'result': {'id': f"minecraft:{rec['output']}", 'count': rec['count']}}
            elif m == 'crafting_shapeless':
                ings = [[f'#{x[1:]}' if x.startswith('#') else f'minecraft:{x}' for x in sl] for sl in rec['slots']]
                raw_rec = {'type': f'minecraft:{m}', 'ingredients': ings,
                           'result': {'id': f"minecraft:{rec['output']}", 'count': rec['count']}}
            else:
                sl = rec['slots'][0]
                ing = [f'#{x[1:]}' if x.startswith('#') else f'minecraft:{x}' for x in sl]
                raw_rec = {'type': f'minecraft:{m}', 'ingredient': ing[0] if len(ing) == 1 else ing,
                           'result': {'id': f"minecraft:{rec['output']}", 'count': rec['count']}}
            z.writestr(f'data/minecraft/recipe/{rid}.json', json.dumps(raw_rec))
        for rid, raw_rec in (extra_recipes or {}).items():
            z.writestr(f'data/minecraft/recipe/{rid}.json', json.dumps(raw_rec))
        # Worldgen ore hosts (26.4 flat format by default)
        feat_targets = {}
        for blk, pairs in base_data['hosts'].items():
            for feat, match in pairs:
                target = (
                    {'predicate_type': 'minecraft:tag_match', 'tag': f'minecraft:{match[1:]}'}
                    if match.startswith('#')
                    else {'predicate_type': 'minecraft:block_match', 'block': f'minecraft:{match}'}
                )
                state = f'minecraft:{blk}' if ore_schema == 'flat' else {'Name': f'minecraft:{blk}'}
                feat_targets.setdefault(feat, []).append({'state': state, 'target': target})
        for feat, targets in feat_targets.items():
            payload = (
                {'type': 'minecraft:ore', 'targets': targets}
                if ore_schema == 'flat'
                else {'type': 'minecraft:ore', 'config': {'targets': targets}}
            )
            z.writestr(f'{feature_prefix}{feat}.json', json.dumps(payload))
    return buf.getvalue()


def validate_access_contract(data):
    """Verify every Minecraft block, item, tag, recipe, ore host and card accessed by the engine still exists."""
    errors = []
    for section in ('blocks', 'items', 'block_tags', 'item_tags', 'recipes', 'hosts'):
        if not data.get(section):
            errors.append(f'minecraft_data.{section}: vacío o ausente')
    if errors:
        raise ValueError('Contrato de acceso roto:\n- ' + '\n- '.join(errors))

    blocks = set(data['blocks'])
    items = set(data['items'])
    btags = data['block_tags']
    itags = data['item_tags']
    recipes = data['recipes']
    hosts = data['hosts']

    def req_block(origin, blk):
        if blk not in blocks:
            errors.append(f'{origin}: falta bloque {blk}')

    def req_item(origin, item):
        if item not in items:
            errors.append(f'{origin}: falta ítem {item}')

    def req_btag(origin, tag, *, member=None):
        vals = btags.get(tag)
        if not vals:
            errors.append(f'{origin}: falta o está vacío tags/block/{tag}')
        elif member is not None and member not in vals:
            errors.append(f'{origin}: {member} ya no pertenece a tags/block/{tag}')

    def req_itag(origin, tag, *, member=None):
        vals = itags.get(tag)
        if not vals:
            errors.append(f'{origin}: falta o está vacío tags/item/{tag}')
        elif member is not None and member not in vals:
            errors.append(f'{origin}: {member} ya no pertenece a tags/item/{tag}')

    # 1) Referential integrity of hosts & recipes (checked before Index so broken refs report cleanly)
    all_host_features = set()
    for ore_blk, pairs in hosts.items():
        req_block('minecraft_data.hosts', ore_blk)
        for feat, match in pairs:
            all_host_features.add(feat)
            if match.startswith('#'):
                req_btag(f'minecraft_data.hosts({ore_blk})', match[1:])
            else:
                req_block(f'minecraft_data.hosts({ore_blk})', match)
    for rid, rec in recipes.items():
        req_item(f'recipe/{rid}.output', rec['output'])
        for slot in rec['slots']:
            for entry in slot:
                if entry.startswith('#'):
                    req_itag(f'recipe/{rid}.slot', entry[1:])
                else:
                    req_item(f'recipe/{rid}.slot', entry)
    if errors:
        raise ValueError('Contrato de integridad referencial roto:\n- ' + '\n- '.join(errors))

    ix = Index(data)

    # 2) block_catalog & block_rules.json
    try:
        block_catalog.validate_against_knowledge(ix)
    except ValueError as exc:
        errors.append(str(exc))

    # 3) family composer / block_catalog accessed tags, blocks, items, hosts, recipes
    for tag in ('mineable/pickaxe', 'needs_diamond_tool', 'needs_iron_tool',
                'needs_stone_tool', 'incorrect_for_wooden_tool',
                'beacon_base_blocks', 'wool', 'occludes_vibration_signals',
                'supports_lily_pad', 'supports_cactus', 'concrete_powders'):
        req_btag('composer', tag)
    for host, rock in block_catalog.ROCKS.items():
        req_block('block_catalog.ROCKS', rock)
        if host.startswith('#'):
            req_btag('block_catalog.ROCKS', host[1:], member=rock)
        else:
            req_block('block_catalog.ROCKS', host)
        if not any(h == host for pairs in hosts.values() for _, h in pairs):
            errors.append(f'block_catalog.ROCKS: ningún ore usa host {host}')
    for gem in block_catalog.SUPPORTED_RESOURCES:
        req_item('block_catalog.SUPPORTED_RESOURCES', gem)
    for metal_blk in block_catalog.METAL:
        req_block('block_catalog.METAL', metal_blk)
        req_btag('block_catalog.METAL', 'beacon_base_blocks', member=metal_blk)
    expected_wools = {c + '_wool' for c in block_catalog.WOOL_COLORS}
    if set(btags.get('wool', [])) != expected_wools:
        errors.append('block_catalog.WOOL_COLORS: tags/block/wool dejó de coincidir con los 16 colores esperados')
    for w in sorted(expected_wools):
        req_block('block_catalog.WOOL_COLORS', w)
        req_itag('block_catalog.WOOL_COLORS', 'wool', member=w)
        req_btag('block_catalog.WOOL_COLORS', 'occludes_vibration_signals', member=w)
    req_block('composer', 'note_block')

    # 4) composer.py accessed tags, blocks, items, item_tags, recipes
    for blk in sorted(composer.THEME):
        req_block('composer.THEME', blk)
    for tag, action, target, line, other in composer.TAGS:
        req_btag(f'composer.TAGS({action}:{target})', tag)
        req_block(f'composer.TAGS({tag})', other)
        if not any(tag in ix.tags[k] for k in composer.THEME):
            errors.append(f'composer.TAGS: ningún bloque de THEME tiene tags/block/{tag}')
    for action, target, url, roles, needs in composer.RELATIONS:
        for blk in roles:
            req_block(f'composer.RELATIONS({action}:{target})', blk)
            if blk not in composer.THEME:
                errors.append(f'composer.RELATIONS({action}:{target}): {blk} no está en THEME')
        for blk in needs:
            req_block(f'composer.RELATIONS({action}:{target})', blk)
    for blk in sorted(composer.HEATED):
        req_block('composer.HEATED', blk)
    req_itag('composer.recipes', 'smelts_to_glass', member='red_sand')
    req_itag('composer.recipes', 'smelts_to_glass', member='sand')
    for src, out in composer.SLABS.items():
        req_block('composer.SLABS', src)
        req_block('composer.SLABS', out)
        want_n = 4 if out == 'cut_copper' else 2
        if not any(r['method'] == 'stonecutting' and r['slots'] == [[src]] and r['output'] == out
                   and r['width'] == 1 and r['count'] == want_n for r in recipes.values()):
            errors.append(f'composer.SLABS: falta receta stonecutting {src} -> {want_n}x {out}')
    for out, (w, pat, n) in composer.PATTERNS.items():
        req_block('composer.PATTERNS', out)
        toks = pat.split()
        want_slots = [[] if v == '-' else [v] for v in toks]
        want_method = 'crafting_shaped' if w else 'crafting_shapeless'
        if not any(r['output'] == out and r['method'] == want_method and r['width'] == w
                   and r['count'] == n and r['slots'] == want_slots for r in recipes.values()):
            errors.append(f'composer.PATTERNS: cambió o falta receta para {out}')
        for tok in toks:
            if tok == '-':
                continue
            if tok.startswith('#'):
                ex = composer.EXAMPLE.get(tok)
                if not ex:
                    errors.append(f'composer.PATTERNS: falta EXAMPLE para {tok}')
                else:
                    req_itag('composer.PATTERNS', tok[1:], member=ex)
                    req_item('composer.EXAMPLE', ex)
            else:
                req_item('composer.PATTERNS', tok)
    req_btag('composer.copper', 'copper', member='copper_block')
    req_block('composer.copper', 'waxed_copper_block')
    req_item('composer.copper', 'honeycomb')
    if recipes.get('waxed_copper_block_from_honeycomb') != dict(
        method='crafting_shapeless', width=0, output='waxed_copper_block', count=1,
        slots=[['copper_block'], ['honeycomb']],
    ):
        errors.append('composer.copper: cambió o falta recipe/waxed_copper_block_from_honeycomb')
    req_block('composer.quartz', 'quartz_block')
    req_block('composer.quartz', 'quartz_pillar')
    if recipes.get('quartz_pillar') != dict(
        method='crafting_shaped', width=1, output='quartz_pillar', count=2,
        slots=[['quartz_block'], ['quartz_block']],
    ):
        errors.append('composer.quartz: cambió o falta recipe/quartz_pillar')

    # 5) End-to-end card generation, manual verification, short_script OPENERS & evidence resolution
    auto_cards = automatic(data)
    mix_cards = compose(data)
    try:
        manual_cards = check_manual(data, catalog())
    except (KeyError, ValueError) as exc:
        errors.append(f'composer.check_manual: {exc}')
        manual_cards = {}

    if Counter(c['family'] for c in auto_cards.values()) != {'ore': 18, 'fabric': 16, 'metal': 5}:
        errors.append(f'composer.automatic: cobertura de familias alterada ({dict(Counter(c["family"] for c in auto_cards.values()))})')
    if len(mix_cards) < 19:
        errors.append(f'composer.compose: se perdieron fichas mix (actual={len(mix_cards)}, esperado>=19)')

    all_cards = {**auto_cards, **mix_cards, **manual_cards}
    for blk in script_writer.OPENERS:
        if blk != 'concrete_powder':
            req_block('script_writer.OPENERS', blk)
        if blk not in all_cards:
            errors.append(f'script_writer.OPENERS: falta ficha generada para {blk}')

    for cid, card in all_cards.items():
        for row in card['clues']:
            for ev in row.get('evidence', ()):
                if ev.startswith('https://'):
                    continue
                if ev.startswith('tags/block/'):
                    req_btag(f'evidence({cid})', ev[len('tags/block/'):])
                elif ev.startswith('not:tags/block/'):
                    req_btag(f'evidence({cid})', ev[len('not:tags/block/'):])
                elif ev.startswith('tags/item/'):
                    req_itag(f'evidence({cid})', ev[len('tags/item/'):])
                elif ev.startswith('recipe/'):
                    rid = ev[len('recipe/'):]
                    if rid not in recipes:
                        errors.append(f'evidence({cid}): falta {ev}')
                elif ev.startswith('worldgen/feature/'):
                    feat = ev[len('worldgen/feature/'):]
                    if feat not in all_host_features:
                        errors.append(f'evidence({cid}): falta {ev}')
                else:
                    errors.append(f'evidence({cid}): prefijo de evidencia no reconocido: {ev}')

    if errors:
        raise ValueError('Contrato de cobertura/acceso incompatible con minecraft_data.json:\n- ' + '\n- '.join(errors))
    return dict(auto=len(auto_cards), mix=len(mix_cards), manual=len(manual_cards), total=len(all_cards))


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=read()
        cls.cards=automatic(cls.data)

    def test_integrity(self):
        d=self.data
        info=summary(d)
        self.assertEqual(d['schema'], SCHEMA)
        self.assertRegex(d['java'], RELEASE_RE)
        self.assertRegex(d['sha256'], r'^[0-9a-f]{64}$')
        self.assertGreaterEqual(len(d['blocks']), 1000)
        self.assertGreaterEqual(len(d['recipes']), 1000)
        self.assertEqual(info['counts']['blocks'], len(d['blocks']))
        self.assertEqual(info['counts']['recipes'], len(d['recipes']))
        items=set(d['items'])
        for rec in d['recipes'].values():
            self.assertIn(rec['output'],items)
            self.assertGreater(rec['count'],0)
            for slot in rec['slots']:
                for x in slot:
                    if x.startswith('#'):
                        self.assertIn(x[1:],d['item_tags'])
                    else:
                        self.assertIn(x,items)
        # Every indexed block tag must contain valid string IDs
        for tag, members in d['block_tags'].items():
            self.assertTrue(isinstance(tag, str) and tag)
            self.assertTrue(all(isinstance(m, str) and m for m in members))

    def test_nested_tags(self):
        ix=Index(self.data)
        self.assertIn('supports_cactus',ix.tags['sand'])
        self.assertIn('occludes_vibration_signals',ix.tags['blue_wool'])
        self.assertIn('glass',ix.uses['red_sand'])
        self.assertNotIn('glass',ix.uses['suspicious_sand'])

    def test_directions(self):
        r=self.data['recipes']['packed_ice']
        self.assertEqual((r['output'],r['count'],r['slots']),('packed_ice',1,[['ice']]*9))
        wrong=deepcopy(self.data)
        wrong['recipes']['packed_ice']['output']='ice'
        with self.assertRaises(ValueError):
            check_manual(wrong,catalog())
        self.assertNotIn('Nine of me make one.',str(catalog()))

    def test_missing_evidence(self):
        d=deepcopy(self.data)
        d['block_tags']['occludes_vibration_signals'].remove('red_wool')
        d['block_tags']['beacon_base_blocks'].remove('emerald_block')
        del d['hosts']['diamond_ore']
        d['recipes']['gold_block']['slots'].pop()
        got=automatic(d)
        for k in ('red_wool','emerald_block','diamond_ore','gold_block'):
            self.assertNotIn(k,got)
        self.assertIn('deepslate_diamond_ore',got)

    def test_inference(self):
        self.assertEqual(Counter(c['family'] for c in self.cards.values()),{'ore':18,'fabric':16,'metal':5})
        self.assertEqual({k:c for k,c in load_cards('auto',Path('missing.json')).items() if c['family']!='mix'},self.cards)
        self.assertEqual(len(load_cards()),66)
        self.assertNotIn('copper_block',self.cards)
        self.assertNotIn('blue_ice',self.cards)
        self.assertNotIn('ice',self.cards)
        facts={k:{r['fact'] for r in card['clues']} for k,card in self.cards.items()}
        self.assertIn('refine:diamond',facts['diamond_ore'])
        self.assertIn('strata:deepslate',facts['deepslate_diamond_ore'])
        self.assertIn('strata:stone',facts['diamond_ore'])
        self.assertIn('strata:netherrack',facts['nether_gold_ore'])
        self.assertEqual(len(set(tuple(sorted(v)) for v in facts.values())),39)

    def test_selection(self):
        for seed in range(40):
            chosen=select(self.cards,None,30,seed)
            self.assertEqual(len(set(chosen)),30)
            self.assertEqual(select(self.cards,None,30,seed),chosen)
            types=[self.cards[k]['family'] for k in chosen]
            self.assertTrue(all(a!=b for a,b in zip(types,types[1:])),seed)

    def test_all_shots(self):
        for name,card in self.cards.items():
            with self.subTest(name=name):
                frame,_=compile_episode(card)
                self.assertEqual(len(card['clues']),3)
                for i,row in enumerate(card['clues']):
                    self.assertTrue(row['evidence'])
                    self.assertLessEqual(len(row['caption']),32)
                    self.assertTrue(any(3*i<=t<3*i+3 for t,_,_ in events(card)))
                for t in (1.75,4.73,8.24,11.87):
                    self.assertEqual(frame(t,144).get_height(),256)


class SyncAndUpgradeTests(unittest.TestCase):
    def test_filters_only_official_releases_not_snapshots(self):
        manifest = {
            'latest': {'release': '26.4', 'snapshot': '26.5-rc-1'},
            'versions': [
                {'id': '26.5-rc-1', 'type': 'snapshot', 'url': 'https://piston-meta.mojang.com/s.json'},
                {'id': '26.4', 'type': 'release', 'url': 'https://piston-meta.mojang.com/26.4.json'},
                {'id': '26.3', 'type': 'release', 'url': 'https://piston-meta.mojang.com/26.3.json'},
            ],
        }
        self.assertEqual(latest_release(manifest)['id'], '26.4')
        self.assertTrue(is_newer('26.4', '26.1.2'))
        self.assertFalse(is_newer('26.4', '26.4'))
        self.assertFalse(is_newer('26.3', '26.4'))
        with self.assertRaises(ValueError):
            is_newer('26.5-rc-1', '26.4')

    def test_version_upgrade_and_new_resources_do_not_break(self):
        base = read()
        old_ver = base['java']
        new_ver = '99.0.0'
        jar_bytes = build_synthetic_jar(
            base,
            new_ver,
            extra_blocks=['meteor_block', 'lunar_brick'],
            extra_items=['meteor_shard'],
            extra_block_tags={
                'mineable/pickaxe': ['meteor_block', 'lunar_brick'],
                'infiniburn_overworld': ['meteor_block'],
                'future_meteor_family': ['meteor_block'],
            },
            extra_recipes={
                'meteor_block_from_shards': {
                    'type': 'minecraft:crafting_shaped',
                    'pattern': ['MM', 'MM'],
                    'key': {'M': 'minecraft:meteor_shard'},
                    'result': {'id': 'minecraft:meteor_block', 'count': 1},
                },
                'lunar_brick_smelt': {
                    'type': 'minecraft:smelting',
                    'ingredient': 'minecraft:meteor_block',
                    'result': {'id': 'minecraft:lunar_brick', 'count': 1},
                },
            },
        )
        jar_sha1 = hashlib.sha1(jar_bytes).hexdigest()
        jar_url = 'https://piston-data.mojang.com/v1/objects/client.jar'
        ver_json = json.dumps({'id': new_ver, 'downloads': {'client': {'url': jar_url, 'sha1': jar_sha1}}}).encode()
        ver_sha1 = hashlib.sha1(ver_json).hexdigest()
        ver_url = 'https://piston-meta.mojang.com/v1/packages/99.0.0.json'
        manifest = json.dumps({
            'latest': {'release': new_ver, 'snapshot': '99.1-rc-1'},
            'versions': [
                {'id': '99.1-rc-1', 'type': 'snapshot', 'url': 'https://piston-meta.mojang.com/snap.json'},
                {'id': new_ver, 'type': 'release', 'url': ver_url, 'sha1': ver_sha1},
                {'id': old_ver, 'type': 'release', 'url': 'https://piston-meta.mojang.com/old.json'},
            ],
        }).encode()

        calls = []
        payloads = {MANIFEST_URL: manifest, ver_url: ver_json, jar_url: jar_bytes}
        def fake_fetch(url, *, expected_sha1=None, **kw):
            calls.append(url)
            raw = payloads[url]
            if expected_sha1 and hashlib.sha1(raw).hexdigest() != expected_sha1:
                raise ValueError('SHA-1 mismatch')
            return raw

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'minecraft_data.json'
            cache = Path(tmp) / 'cache'
            write_atomic(db, base, backup=False)

            # 1) Upgrade triggers download, backup & re-extraction (validated against full access contract)
            res = sync_latest(db, cache, fetcher=fake_fetch, validator=validate_access_contract)
            self.assertTrue(res['updated'])
            self.assertEqual(res['previous'], old_ver)
            self.assertEqual(res['version'], new_ver)
            self.assertTrue(Path(res['backup']).is_file())
            self.assertEqual(res['blocks'], len(base['blocks']) + 2)
            self.assertEqual(res['recipes'], len(base['recipes']) + 2)

            # 2) New resources are cleanly indexed and nothing breaks downstream
            upgraded = read(db)
            ix = Index(upgraded)
            self.assertIn('meteor_block', ix.blocks)
            self.assertIn('future_meteor_family', ix.tags['meteor_block'])
            self.assertIn('meteor_block_from_shards', ix.makes['meteor_block'])
            self.assertIn('lunar_brick_smelt', ix.uses['meteor_block'])

            auto_cards = automatic(upgraded)
            mix_cards = compose(upgraded)
            manual_cards = check_manual(upgraded, catalog())
            self.assertEqual(len(auto_cards), len(automatic(base)))
            self.assertEqual(len(mix_cards), len(compose(base)))
            self.assertEqual(len(manual_cards), len(catalog()))
            for c in (*auto_cards.values(), *mix_cards.values(), *manual_cards.values()):
                check_difficulty(c)
            frame, _ = compile_episode(mix_cards['magma_block'])
            self.assertEqual(frame(1.5, 144).get_height(), 256)

            # 3) Running sync again on the same version is a no-op (no JAR re-download)
            calls.clear()
            res2 = sync_latest(db, cache, fetcher=fake_fetch)
            self.assertFalse(res2['updated'])
            self.assertEqual(calls, [MANIFEST_URL])

    def test_sha1_mismatch_preserves_existing_db(self):
        base = read()
        ver_url = 'https://piston-meta.mojang.com/v1/packages/99.0.0.json'
        jar_url = 'https://piston-data.mojang.com/v1/objects/bad.jar'
        ver_json = json.dumps({'id': '99.0.0', 'downloads': {'client': {'url': jar_url, 'sha1': '0' * 40}}}).encode()
        manifest = json.dumps({
            'latest': {'release': '99.0.0', 'snapshot': '99.1-rc-1'},
            'versions': [{'id': '99.0.0', 'type': 'release', 'url': ver_url}],
        }).encode()
        def bad_fetch(url, *, expected_sha1=None, **kw):
            raw = {MANIFEST_URL: manifest, ver_url: ver_json, jar_url: b'corrupted'}[url]
            if expected_sha1 and hashlib.sha1(raw).hexdigest() != expected_sha1:
                raise ValueError('SHA-1 mismatch')
            return raw

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'minecraft_data.json'
            write_atomic(db, base, backup=False)
            with self.assertRaises(ValueError):
                sync_latest(db, Path(tmp) / 'cache', fetcher=bad_fetch)
            self.assertEqual(read(db)['java'], base['java'])

    def test_sync_rejects_breaking_mojang_rename_and_preserves_db(self):
        """If a future Minecraft release renames a tag we rely on (like 26.4 did), sync fails and keeps old DB."""
        base = read()
        new_ver = '99.0.0'
        jar_bytes = build_synthetic_jar(
            base,
            new_ver,
            rename_block_tags={'convertible_to_mud': 'turns_into_mud', 'concrete_powders': 'falling_concrete'},
        )
        jar_sha1 = hashlib.sha1(jar_bytes).hexdigest()
        jar_url = 'https://piston-data.mojang.com/v1/objects/breaking.jar'
        ver_json = json.dumps({'id': new_ver, 'downloads': {'client': {'url': jar_url, 'sha1': jar_sha1}}}).encode()
        ver_sha1 = hashlib.sha1(ver_json).hexdigest()
        ver_url = 'https://piston-meta.mojang.com/v1/packages/99.0.0.json'
        manifest = json.dumps({
            'latest': {'release': new_ver},
            'versions': [{'id': new_ver, 'type': 'release', 'url': ver_url, 'sha1': ver_sha1}],
        }).encode()
        payloads = {MANIFEST_URL: manifest, ver_url: ver_json, jar_url: jar_bytes}
        def fake_fetch(url, *, expected_sha1=None, **kw):
            return payloads[url]

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'minecraft_data.json'
            write_atomic(db, base, backup=False)
            with self.assertRaises(ValueError) as ctx:
                sync_latest(db, Path(tmp) / 'cache', fetcher=fake_fetch, validator=validate_access_contract)
            msg = str(ctx.exception)
            self.assertIn('convertible_to_mud', msg)
            self.assertIn('concrete_powders', msg)
            self.assertEqual(read(db)['java'], base['java'])


class AccessCoverageContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read()

    def test_full_access_contract_passes_on_current_knowledge(self):
        summary_cards = validate_access_contract(self.data)
        self.assertEqual(summary_cards, {'auto': 39, 'mix': 19, 'manual': 8, 'total': 66})

    def test_renamed_block_tag_fails_loudly(self):
        critical_tags = (
            'convertible_to_mud',
            'concrete_powders',
            'mineable/pickaxe',
            'supports_cactus',
            'supports_lily_pad',
            'occludes_vibration_signals',
            'beacon_base_blocks',
            'stone_ore_replaceables',
            'copper',
            'anvil',
        )
        for tag in critical_tags:
            with self.subTest(tag=tag):
                broken = deepcopy(self.data)
                broken['block_tags'][tag + '_renamed'] = broken['block_tags'].pop(tag)
                with self.assertRaises(ValueError) as ctx:
                    validate_access_contract(broken)
                self.assertIn(tag, str(ctx.exception))

    def test_renamed_item_tag_fails_loudly(self):
        for tag in ('smelts_to_glass', 'planks', 'stone_crafting_materials', 'wool'):
            with self.subTest(tag=tag):
                broken = deepcopy(self.data)
                new_tag = tag + '_renamed'
                broken['item_tags'][new_tag] = broken['item_tags'].pop(tag)
                # Mirror what Mojang does on a real rename: its own recipes point to the new tag name.
                for rec in broken['recipes'].values():
                    rec['slots'] = [
                        [('#' + new_tag) if x == '#' + tag else x for x in slot]
                        for slot in rec['slots']
                    ]
                with self.assertRaises(ValueError) as ctx:
                    validate_access_contract(broken)
                self.assertIn(tag, str(ctx.exception))

    def test_removed_accessed_block_fails_loudly(self):
        for blk in ('magma_block', 'mud', 'nether_portal', 'glowstone', 'note_block', 'emerald_block'):
            with self.subTest(block=blk):
                broken = deepcopy(self.data)
                broken['blocks'].remove(blk)
                with self.assertRaises(ValueError) as ctx:
                    validate_access_contract(broken)
                self.assertIn(blk, str(ctx.exception))

    def test_changed_or_removed_accessed_recipe_fails_loudly(self):
        # 1) Removed named recipe
        for rid in ('quartz_pillar', 'waxed_copper_block_from_honeycomb', 'packed_ice', 'honey_block'):
            with self.subTest(recipe=rid):
                broken = deepcopy(self.data)
                del broken['recipes'][rid]
                with self.assertRaises(ValueError) as ctx:
                    validate_access_contract(broken)
                self.assertIn(rid, str(ctx.exception))

        # 2) Altered pattern recipe (furnace)
        broken_furnace = deepcopy(self.data)
        broken_furnace['recipes']['furnace']['count'] = 2
        with self.assertRaises(ValueError) as ctx:
            validate_access_contract(broken_furnace)
        self.assertIn('furnace', str(ctx.exception))

        # 3) Removed slab stonecutting recipe
        broken_slab = deepcopy(self.data)
        broken_slab['recipes'] = {
            k: v for k, v in broken_slab['recipes'].items()
            if not (v['method'] == 'stonecutting' and v['output'] == 'stone_slab' and v['slots'] == [['stone']])
        }
        with self.assertRaises(ValueError) as ctx:
            validate_access_contract(broken_slab)
        self.assertIn('stone_slab', str(ctx.exception))

    def test_moved_worldgen_dir_or_changed_ore_schema_fails_extract(self):
        # 1) Mojang moves worldgen/feature/ -> worldgen/ore_feature/
        moved_jar = build_synthetic_jar(
            self.data, '99.0.0', feature_prefix='data/minecraft/worldgen/ore_feature/'
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'moved.jar'
            p.write_bytes(moved_jar)
            with self.assertRaises(ValueError) as ctx:
                extract(p, expected_version='99.0.0')
            self.assertIn('hosts', str(ctx.exception))

        # 2) Mojang nests ore targets under config instead of root targets
        nested_jar = build_synthetic_jar(self.data, '99.0.0', ore_schema='nested')
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'nested.jar'
            p.write_bytes(nested_jar)
            with self.assertRaises(ValueError) as ctx:
                extract(p, expected_version='99.0.0')
            self.assertIn('targets', str(ctx.exception))


if __name__=='__main__':
    unittest.main()
