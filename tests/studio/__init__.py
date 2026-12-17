"""Studio unit tests."""
from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_ROOT / 'whatamicraft' / 'studio'), str(_ROOT / 'whatamicraft' / 'engine')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
