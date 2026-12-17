"""Nearest-neighbor Minecraft texture loader from local client JAR or resource packs.

Reads `assets/minecraft/textures/block/*.png` directly from:
1) `WAC_TEXTURE_PACK` env var (a `.zip` resource pack, unpacked pack dir, or `'off'`)
2) `WAC_MC_JAR` env var (explicit Minecraft client `.jar`)
3) Local offline cache `~/.cache/whatamicraft/minecraft/*/minecraft-*-client.jar`

No game textures are stored in the repository; if no local JAR/pack is present
(e.g. CI or sandbox), returns `None` so `art.py` falls back seamlessly to procedural art.
"""
from functools import lru_cache
import io
import os
from pathlib import Path
import zipfile
import cairo as ca

CACHE_ROOT = Path.home() / '.cache/whatamicraft/minecraft'
BLOCK_PREFIX = 'assets/minecraft/textures/block/'

_DYE_NAMES = (
    'white', 'orange', 'magenta', 'light_blue', 'yellow', 'lime', 'pink', 'gray',
    'light_gray', 'cyan', 'purple', 'blue', 'brown', 'green', 'red', 'black',
)

# Internal non-Minecraft materials that must always stay custom procedural art.
_INTERNAL_ONLY = frozenset({
    'mystery', 'plinth', 'handle',
    'fluff', 'breast', 'wing', 'beak', 'foot', 'tuft', 'eye', 'shine',
})

# Cropped sub-regions (x, y, w, h in 0..1 of the 16x16 frame) for articulated piston parts.
_CROP_REGIONS = {
    ('base', 0): ('piston_side', (0.0, 0.25, 1.0, 0.75)),
    ('base', 1): ('piston_side', (0.0, 0.25, 1.0, 0.75)),
    ('base', 2): ('piston_inner', (0.0, 0.0, 1.0, 1.0)),
    ('head', 0): ('piston_side', (0.0, 0.0, 1.0, 0.25)),
    ('head', 1): ('piston_side', (0.0, 0.0, 1.0, 0.25)),
    ('head', 2): ('piston_top_sticky', (0.0, 0.0, 1.0, 1.0)),
    ('rod', 0): ('oak_planks', (0.0, 0.0, 1.0, 1.0)),
    ('rod', 1): ('oak_planks', (0.0, 0.0, 1.0, 1.0)),
    ('rod', 2): ('oak_planks', (0.0, 0.0, 1.0, 1.0)),
}

# Maps internal material keys to (front, side, top) texture stems inside `textures/block/`.
_DIRECT_MAP = {
    'honey': ('honey_block_side', 'honey_block_side', 'honey_block_top'),
    'jelly': ('slime_block', 'slime_block', 'slime_block'),
    'ice': ('ice', 'ice', 'ice'),
    'packed': ('packed_ice', 'packed_ice', 'packed_ice'),
    'water': ('water_still', 'water_still', 'water_still'),
    'glass': ('glass', 'glass', 'glass'),
    'sand': ('sand', 'sand', 'sand'),
    'powder': ('cyan_concrete_powder', 'cyan_concrete_powder', 'cyan_concrete_powder'),
    'solid': ('cyan_concrete', 'cyan_concrete', 'cyan_concrete'),
    'cactus': ('cactus_side', 'cactus_side', 'cactus_top'),
    'kiln': ('furnace_front_on', 'furnace_side', 'furnace_top'),
    'speaker': ('note_block', 'note_block', 'note_block'),
    'solar': ('daylight_detector_side', 'daylight_detector_side', 'daylight_detector_top'),
    'lunar': ('daylight_detector_side', 'daylight_detector_side', 'daylight_detector_inverted_top'),
    'STONE': ('stone', 'stone', 'stone'),
    'WOOL': ('pink_wool', 'pink_wool', 'pink_wool'),
    'GOLD': ('gold_block', 'gold_block', 'gold_block'),
}

_MIX_MAP = {
    'magma_block': ('magma', 'magma', 'magma'),
    'lava': ('lava_still', 'lava_still', 'lava_still'),
    'piston': ('piston_side', 'piston_side', 'piston_top'),
    'sticky_piston': ('piston_side', 'piston_side', 'piston_top_sticky'),
    'quartz_block': ('quartz_block_side', 'quartz_block_side', 'quartz_block_top'),
    'smooth_quartz': ('quartz_block_bottom', 'quartz_block_bottom', 'quartz_block_bottom'),
    'quartz_column': ('quartz_pillar_side', 'quartz_pillar_side', 'quartz_pillar_top'),
    'sandstone': ('sandstone', 'sandstone', 'sandstone_top'),
    'smooth_sandstone': ('sandstone_top', 'sandstone_top', 'sandstone_top'),
    'red_sandstone': ('red_sandstone', 'red_sandstone', 'red_sandstone_top'),
    'smooth_red_sandstone': ('red_sandstone_top', 'red_sandstone_top', 'red_sandstone_top'),
    'basalt': ('basalt_side', 'basalt_side', 'basalt_top'),
    'polished_basalt': ('polished_basalt_side', 'polished_basalt_side', 'polished_basalt_top'),
    'lit': ('redstone_lamp_on', 'redstone_lamp_on', 'redstone_lamp_on'),
}

_ORE_ITEM_STEM = {
    'diamond': 'diamond',
    'emerald': 'emerald',
    'gold_ingot': 'gold',
    'iron_ingot': 'iron',
    'copper_ingot': 'copper',
    'redstone': 'redstone',
    'lapis_lazuli': 'lapis',
    'coal': 'coal',
    'quartz': 'quartz',
}

_METAL_ITEM_STEM = {
    'diamond': 'diamond_block',
    'emerald': 'emerald_block',
    'gold_ingot': 'gold_block',
    'iron_ingot': 'iron_block',
    'netherite_ingot': 'netherite_block',
    'copper_ingot': 'copper_block',
}

# Translucent or grayscale-tinted textures that need a matching backing or biome tint.
_BACKING = {
    'honey_block_side': (0.94, 0.67, 0.16),
    'honey_block_top': (0.96, 0.72, 0.22),
    'slime_block': (0.49, 0.80, 0.37),
    'ice': (0.56, 0.73, 0.99),
    'glass': (0.76, 0.89, 0.96),
}
_TINT_RGB = {
    'water_still': (0.25, 0.52, 0.96),
}


def resolve_stem(material: str, face: int) -> str | None:
    """Resolve an internal WhatAmICraft material + face (0=front, 1=side, 2=top) to a Minecraft block stem."""
    if material in _INTERNAL_ONLY:
        return None
    idx = 2 if face == 2 else (1 if face == 1 else 0)
    if (material, idx) in _CROP_REGIONS:
        return _CROP_REGIONS[(material, idx)][0]
    if material in _DIRECT_MAP:
        return _DIRECT_MAP[material][idx]
    if material.startswith('dye') and material[3:].isdigit():
        dye_idx = int(material[3:])
        if 0 <= dye_idx < len(_DYE_NAMES):
            return f'{_DYE_NAMES[dye_idx]}_concrete'
    if material.startswith('mix:'):
        key = material[4:]
        if key in _MIX_MAP:
            return _MIX_MAP[key][idx]
        return key
    if material.startswith('proc:'):
        parts = material.split(':')
        if len(parts) != 4:
            return None
        _, family, base, item = parts
        if family == 'rock':
            return base
        if family == 'ore':
            stem = _ORE_ITEM_STEM.get(item)
            if not stem:
                return None
            if base == 'deepslate':
                return f'deepslate_{stem}_ore'
            if base == 'netherrack':
                return f'nether_{stem}_ore'
            return f'{stem}_ore'
        if family == 'metal':
            return _METAL_ITEM_STEM.get(item)
        if family == 'fabric':
            return f'{item}_wool'
        if family == 'beacon':
            return 'beacon'
        return None
    # Allow direct Minecraft block IDs (e.g. 'diamond_block', 'crying_obsidian')
    if ':' not in material and material.replace('_', '').isalnum() and material.islower():
        return material
    return None


def _candidate_sources() -> list[Path]:
    pack_env = os.environ.get('WAC_TEXTURE_PACK', '').strip()
    if pack_env.lower() in ('off', 'none', '0', 'false'):
        return []
    sources: list[Path] = []
    if pack_env:
        p = Path(pack_env).expanduser()
        if p.exists():
            sources.append(p)
    jar_env = os.environ.get('WAC_MC_JAR', '').strip()
    if jar_env:
        p = Path(jar_env).expanduser()
        if p.is_file():
            sources.append(p)
    if CACHE_ROOT.is_dir():
        jars = sorted(CACHE_ROOT.glob('*/minecraft-*-client.jar'), reverse=True)
        sources.extend(jars)
    return sources


@lru_cache(maxsize=8)
def _open_zip(path_str: str) -> zipfile.ZipFile:
    return zipfile.ZipFile(path_str, 'r')


def _read_png_bytes(stem: str) -> bytes | None:
    rel = f'{BLOCK_PREFIX}{stem}.png'
    for src in _candidate_sources():
        if src.is_dir():
            fp = src / rel
            if not fp.is_file():
                fp = src / f'{stem}.png'
            if fp.is_file():
                return fp.read_bytes()
        elif src.is_file() and src.suffix.lower() in ('.jar', '.zip'):
            try:
                zf = _open_zip(str(src))
                return zf.read(rel)
            except (KeyError, zipfile.BadZipFile, OSError):
                continue
    return None


def _compose_surface(png_bytes: bytes, stem: str, size: int = 384, crop: tuple[float, float, float, float] | None = None) -> ca.ImageSurface:
    src = ca.ImageSurface.create_from_png(io.BytesIO(png_bytes))
    sw, sh = src.get_width(), src.get_height()
    # Animated strips (magma, lava, water, sea_lantern, prismarine) stack square frames vertically.
    frame = min(sw, sh) if sw > 0 and sh > 0 else 16
    cx, cy, cw, ch = crop if crop is not None else (0.0, 0.0, 1.0, 1.0)

    surf = ca.ImageSurface(ca.FORMAT_RGB24, size, size)
    c = ca.Context(surf)

    if stem in _BACKING:
        c.set_source_rgb(*_BACKING[stem])
        c.paint()
        if stem in ('honey_block_side', 'honey_block_top', 'slime_block'):
            # Replicate Minecraft's translucent outer shell + visible inset opaque inner cube.
            is_slime = stem == 'slime_block'
            pad = size * (0.1875 if is_slime else 0.125)
            inner = size - 2 * pad
            c.save()
            c.translate(pad, pad)
            inner_scale = inner / frame
            c.scale(inner_scale, inner_scale)
            c.set_source_surface(src, 0, 0)
            c.get_source().set_filter(ca.FILTER_NEAREST)
            c.rectangle(0, 0, frame, frame)
            c.fill()
            c.restore()
            # Richer core contrast so the inset jelly cube reads unmistakably inside the shell
            c.set_source_rgba(*( (0.20, 0.56, 0.16, 0.42) if is_slime else (0.76, 0.36, 0.03, 0.46) ))
            c.rectangle(pad, pad, inner, inner)
            c.fill()
            c.set_source_rgba(*( (0.16, 0.45, 0.12, 0.55) if is_slime else (0.64, 0.28, 0.02, 0.52) ))
            c.set_line_width(size / 32)
            c.rectangle(pad, pad, inner, inner)
            c.stroke()

    c.save()
    c.scale(size / (frame * cw), size / (frame * ch))
    c.translate(-frame * cx, -frame * cy)
    c.set_source_surface(src, 0, 0)
    c.get_source().set_filter(ca.FILTER_NEAREST)
    c.rectangle(frame * cx, frame * cy, frame * cw, frame * ch)
    c.fill()
    c.restore()

    if stem in _TINT_RGB:
        c.save()
        c.set_operator(ca.OPERATOR_MULTIPLY)
        c.set_source_rgb(*_TINT_RGB[stem])
        c.rectangle(0, 0, size, size)
        c.fill()
        c.restore()

    return surf


def active_source() -> Path | None:
    """Return the active Minecraft JAR or texture pack path, or None if using procedural fallback."""
    sources = _candidate_sources()
    return sources[0] if sources else None


def load_face(material: str, face: int, size: int = 384) -> ca.ImageSurface | None:
    """Load a crisp nearest-neighbor 384x384 Cairo surface for a Minecraft block face, or None."""
    idx = 2 if face == 2 else (1 if face == 1 else 0)
    crop = _CROP_REGIONS[(material, idx)][1] if (material, idx) in _CROP_REGIONS else None
    stem = resolve_stem(material, face)
    if not stem:
        return None
    raw = _read_png_bytes(stem)
    if raw is None and ':' not in material:
        # Try multi-face Minecraft naming convention (`<id>_top` / `<id>_side`) for raw block IDs
        alt = f'{stem}_top' if idx == 2 else f'{stem}_side'
        raw = _read_png_bytes(alt)
        if raw is not None:
            stem = alt
    if raw is None:
        return None
    return _compose_surface(raw, stem, size=size, crop=crop)
