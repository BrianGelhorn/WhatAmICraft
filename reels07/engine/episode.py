"""Shared entry point. The ending must belong to its action family."""
from pathlib import Path
from functools import partial
import json
from plan import load_plan
from audio import soundtrack

def episode(name):
    if name == 'note':
        from music import frame
        return frame, soundtrack
    if name in ('solar','control'):
        import solar
        from reference import CONTROLS
        data=json.loads(Path(__file__).with_name('daylight.json').read_text())
        if data['ending']!='switch' or [c['action'] for c in data['clues']]!=['torch','dawn','flip']:
            raise ValueError('Unexpected detector configuration')
        controls=CONTROLS
        return partial(solar.frame,data=data,controls=controls),partial(soundtrack,plan=data,controls=controls)
    from scene import frame
    data=load_plan(Path(name))
    if data['material']!='jelly' or data['answer']!=['SLIME','BLOCK'] or data.get('ending','bounce')!='bounce':
        raise ValueError('This template requires a Slime Block. Add a matching ending first.')
    return partial(frame,data=data),partial(soundtrack,plan=data)
