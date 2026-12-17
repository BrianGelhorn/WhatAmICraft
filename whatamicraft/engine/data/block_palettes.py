"""Visual palettes for clue accents, wool and resource artwork."""
import json
from pathlib import Path

_PALETTES = json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
COLORS = {k: tuple(v) for k, v in _PALETTES['colors'].items()}
PIGMENTS = dict(_PALETTES['pigments'])
GEMS = {k: tuple(v) for k, v in _PALETTES['gems'].items()}
