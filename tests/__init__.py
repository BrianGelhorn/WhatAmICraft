"""Test suite package bootstrap: exposes repo root, engine, and studio on sys.path."""
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = REPO_ROOT / 'whatamicraft' / 'engine'
STUDIO_DIR = REPO_ROOT / 'whatamicraft' / 'studio'

for _p in (str(REPO_ROOT), str(STUDIO_DIR), str(ENGINE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
