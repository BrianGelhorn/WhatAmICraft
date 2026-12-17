"""Registered three-second shots. Each action lives in its own module.

A shot module exports ``SPECS`` (one or more ``Shot`` descriptors). The engine
builds ``SHOT_SPECS`` and ``ACTIONS`` from them, so cues and metadata stay next
to the drawing code instead of being repeated across the pipeline.
"""
from .common import LAND, HEAT, SPLASH, stand, spray, skiff, bottle
from .boat import SPECS as _boat
from .torch import SPECS as _torch
from .craft import SPECS as _craft
from .fall import SPECS as _fall
from .grow import SPECS as _grow
from .wall import SPECS as _wall
from .smelt import SPECS as _smelt
from .palette import SPECS as _palette
from .flood import SPECS as _flood
from .pistons import SPECS as _pistons

from .boat import boat
from .torch import torch
from .craft import craft
from .fall import fall
from .grow import grow
from .wall import wall
from .smelt import smelt
from .palette import palette
from .flood import flood
from .pistons import sticky_piston, lift, bounce

# Order defines the public ACTIONS iteration order.
_ALL_SPECS = (
    *_boat, *_torch, *_craft, *_fall, *_grow, *_wall,
    *_smelt, *_palette, *_flood, *_pistons,
)
SHOT_SPECS = {spec.name: spec for spec in _ALL_SPECS}
ACTIONS = {name: spec.draw for name, spec in SHOT_SPECS.items()}
