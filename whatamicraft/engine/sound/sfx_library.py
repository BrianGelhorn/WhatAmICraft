"""Offline, opt-out selection from a small private, preprocessed Foley bank."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import wave

import numpy as np

BANK = Path(__file__).resolve().parents[3] / 'local/audio/edwin-arenas/bank'
MINECRAFT = BANK.parents[1] / 'minecraft/bank'
SR = 48000
# Per action: target duration, max duration, max preroll, target spectral centroid (Hz).
PROFILES = {
    'chick': (.29, .33, .09, 5900), 'sand_land': (.31, .36, .12, 4300),
    'motion': (.24, .40, .18, 900), 'fall': (.48, .55, .27, 620),
    'click': (.09, .23, .04, 2900), 'bounce': (.11, .17, .05, 730),
    'water': (.30, .36, .14, 750), 'score': (.14, .20, .03, 850),
}


class Foley:
    def __init__(self, key, folder=None):
        self.folder = Path(folder) if folder else BANK
        self.key = str(key)
        self.used = []
        self.index = []
        if os.environ.get('WAC_SFX', '').lower() in ('off', 'synth'):
            return
        try:
            rows = json.loads((self.folder / 'index.json').read_text(encoding='utf8'))
            if isinstance(rows, list):
                self.index = [r for r in rows if isinstance(r, dict)]
        except (OSError, ValueError):
            pass

    def pick(self, slot, at):
        """Return (start, mono) or None. Never autoplay arbitrary source files."""
        if slot not in PROFILES or len(self.used) >= 9:
            return None
        if any(abs(at-e['at']) < .55 for e in self.used):
            return None
        target, limit, before, hz = PROFILES[slot]
        ranked = []
        for r in self.index:
            if r.get('slot') != slot:
                continue
            try:
                key = r['id']
                if not isinstance(key, str) or not re.fullmatch('[0-9a-f]{12}', key):
                    continue
                if any(e['id'] == key for e in self.used):
                    continue
                n, peak = int(r['frames']), int(r['anchor'])
                if not (0 <= peak < n <= SR * limit and peak/SR <= min(at, before)):
                    continue
                distance = abs(n/SR-target)/target + .25*abs(int(r['hz'])-hz)/hz
                if distance > .85:
                    continue
                jitter = hashlib.sha256((self.key + ':' + key).encode()).digest()[0]/500
                ranked.append((distance + jitter, key, r))
            except (KeyError, ValueError, OverflowError, TypeError):
                continue
        for _, key, row in sorted(ranked, key=lambda item: item[:2]):
            try:
                path = self.folder / (key + '.wav')
                if path.is_symlink() or path.stat().st_size > 64000:
                    continue
                data = path.read_bytes()
                if hashlib.sha256(data).hexdigest() != row.get('sha256'):
                    continue
                n = int(row['frames'])
                with wave.open(io.BytesIO(data), 'rb') as w:
                    if w.getparams()[:4] != (1, 2, SR, n):
                        continue
                    x = np.frombuffer(w.readframes(n), '<i2').astype(float)/32768
                if len(x) != n or not .015 <= np.mean(x*x)**.5 <= .22 or abs(x).max() > .97:
                    continue
                start = at-int(row['anchor'])/SR
                self.used.append(dict(slot=slot, id=key, at=round(at, 5), source='minecraft' if self.folder == MINECRAFT else 'edwin-arenas'))
                return start, x
            except (OSError, EOFError, wave.Error, ValueError):
                continue
        return None
