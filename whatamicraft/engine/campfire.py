"""Backwards-compatible shim; reusable epilogues and gestures now live in engine/epilogues.py."""
from epilogues import (
    blend,
    curious_duck,
    dry_off,
    heart,
    mallow,
    mallow_share as gift,
    platform,
    stick,
)

__all__ = ['blend', 'curious_duck', 'dry_off', 'gift', 'heart', 'mallow', 'platform', 'stick']
