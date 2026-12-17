"""Shared local data and cache paths for WhatAmICraft."""
import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("WAC_DATA", Path.home() / ".local" / "share" / "whatamicraft"))
CACHE_DIR = Path(os.environ.get("WAC_CACHE", Path.home() / ".cache" / "whatamicraft"))
NARRATION_DIR = DATA_DIR / "narration"
ALEX_NARRATION_DIR = NARRATION_DIR / "alex"
MC_CACHE_DIR = CACHE_DIR / "minecraft"
SIM_CACHE_DIR = CACHE_DIR / "sim_media"
