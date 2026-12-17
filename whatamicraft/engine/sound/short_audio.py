"""Offline 48 kHz mix. Sound clues follow shot time, speech keeps natural pitch."""
import wave

import numpy as np

from whatamicraft.engine.sound.audio import SR
from whatamicraft.engine.sound.sound_cues import events
from whatamicraft.engine.script.timeline import CUTS, REPRISE, SHORT_LENGTH as LENGTH, SHORT_REVEAL as REVEAL, STARTS, WINDOWS


def cues(card, rows):
    if card['id'] == 'note_block':
        from whatamicraft.engine.script.timeline import SOLOS
        for i, beats in enumerate(SOLOS):
            for beat in beats:
                yield CUTS[i]+beat*(CUTS[i+1]-CUTS[i])/3, ('impact','note_strings','note_bell')[i], 0
        return
    if card['id'] == 'daylight_detector':
        for n in range(10):
            yield 2.2+.14*n, 'plink', n
            yield 4.78+.14*n, 'plink', n
        yield .24,'ember',0
        return
    # Existing Foley cues belong to the original three-second shot clock.
    for t, effect, n in events(dict(card, clues=rows)):
        if t < 9:
            i = int(t // 3)
            yield CUTS[i]+(t/3-i)*(CUTS[i+1]-CUTS[i]), effect, n
    if rows[0]['action'] in REPRISE:
        for t, effect, n in events(dict(card, clues=rows)):
            if t < 2.3:
                yield REVEAL+.88+t/1.95, effect, n


def speech(path, window):
    with wave.open(str(path),'rb') as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, 24000):
            raise ValueError('Se requiere voz PCM mono de 24 kHz')
        if not 4800 <= f.getnframes() <= int(24000*window):
            raise ValueError('La voz queda fuera de la pista')
        x = np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float)/32768
        if len(x) != f.getnframes() or np.max(np.abs(x)) < .01:
            raise ValueError('Línea de voz incompleta')
    # Even out differences between lines without amplifying breaths in pauses.
    x -= x.mean()
    level = np.sqrt(np.mean(x*x))
    x = np.tanh(x * min(6., .185/level))
    return np.interp(np.arange(len(x)*2)/2, np.arange(len(x)), x)


def soundtrack(path, *, card, rows, voices, style=None):
    n_samples = SR * LENGTH
    clock = np.arange(n_samples)/SR
    music = np.zeros((n_samples,2))
    effects = np.zeros_like(music)
    narration = np.zeros(n_samples)
    duck = np.zeros(n_samples)
    rng = np.random.default_rng(808)

    def add(bus, at, signal, gain, pan=0):
        start = round(at*SR)
        n = min(len(signal), n_samples-start)
        if n <= 0:
            return
        fade = np.minimum(1, np.arange(n)[::-1]/240)
        bus[start:start+n] += (signal[:n]*gain*fade)[:,None]*np.sqrt([1-pan,1+pan])

    def osc(phase):
        return np.sin(2*np.pi*phase)

    for at, window, file in zip(STARTS, WINDOWS, voices):
        x = speech(file, window)
        a = round(at*SR)
        narration[a:a+len(x)] = x
        envelope = np.minimum((clock-at+.06)/.06,(at+len(x)/SR+.16-clock)/.16)
        duck = np.maximum(duck, np.clip(envelope,0,1))

    t = clock[:SR]
    attack = np.minimum(1,520*t)
    # Bouncy bass, short off-beats and a deliberate gap before the answer.
    for j in range(18):
        if j == 13:
            continue
        at = j/2
        bass = (73.42, 98, 87.31, 110, 73.42)[j//4]
        bass *= {"duel": 1.12246, "macro": .8909}.get(style, 1)
        add(music,at,(osc(bass*t)+.35*osc(2*bass*t))*np.exp(-6*t)*attack,.185)
        if j%2 == 0:
            add(music,at,osc(54*t+2.68*(1-np.exp(-44*t)))*np.exp(-12*t),.405)
        else:
            snap = rng.normal(size=len(t))*np.exp(-49*t)
            add(music,at,snap+.53*osc(186*t)*np.exp(-22*t),.088,.1)
        f = 293.665 * 2**((0,7,12,4,9,4,7,12)[j%8]/12)
        tick = (osc(f*t)+.27*osc(2*f*t))*attack*np.exp(-15*t)
        if rows[0]['action'] not in ('play','timbre') or at>=2:
            add(music,at+.25,tick,.064,(-1)**j*.34)
        add(music,at+.25,np.diff(rng.normal(size=len(t)+1))*np.exp(-65*t),.023,-.23)

    timeline = cues(card, rows)
    if style == 'duel':
        timeline = [(0,'splash',0),(2,'plink',1),(2.65,'plink',4),(4,'impact',0),
                    (5,'plink',2),(5.5,'plink',4),(6,'plink',6),(6.8,'down',0)]
    elif style == 'macro':
        timeline = [(0,'swish',1),(.55,'plink',3),(1.15,'plink',6),(1.92,'swish',0)] + [
            (at+2,kind,i) for at,kind,i in timeline if at<4]
    for at, kind, index in timeline:
        if kind.startswith('note_'):
            f = 293.665 * 2**(index/12)
            harmonics = {'note_bit':(1,3,5,7,9),'note_strings':(.5,1,1.5,2),
                         'note_bell':(1,2.69,4.12),'note_chime':(4,4.01,8),
                         'note_vibes':(1,3.99,9.11)}[kind]
            x = sum(osc(f*h*t)/(1+1.5*j) for j,h in enumerate(harmonics))
            add(effects,at,x*np.exp(-7*t)*attack,.25)
        elif kind in ('ding','plink'):
            f = 392*2**((0,2,4,7,9,12,14,16,19,21)[index%10]/12)
            add(effects,at,(osc(f*t)+.25*osc(f*2*t))*attack*np.exp(-14*t),.15,(index%8-4)*.07)
        elif kind == 'impact':
            add(effects,at,osc(74*t+4*(1-np.exp(-47*t)))*np.exp(-13*t),.33)
            add(effects,at,rng.normal(size=len(t))*np.exp(-37*t),.099)
        elif kind in ('swish','ember','splash'):
            noise = np.convolve(rng.normal(size=len(t)),np.ones(22)/22,'same')
            add(effects,at,noise*np.exp(-14*t)*attack,.17,(-1)**index*.28)
            if kind == 'splash':
                add(effects,at,osc(310*t+1520*t*t)*np.exp(-19*t)*attack,.12)
        else:
            slide = -194 if kind=='down' else 381
            add(effects,at,osc(202*t+slide*t*t+1.2*np.sin(29*t))*np.exp(-11*t)*attack,.19)

    for at,f in ((6.4,587.33),(6.6,739.99)):
        add(effects,at,osc(f*t)*np.exp(-23*t)*attack,.20)
    for i, ratio in enumerate((1,1.25,1.5,2,2.5)):
        add(effects,REVEAL+i*.066,osc(392*ratio*t)*np.exp(-5*t)*attack,.17,(i-2)*.24)
    bed = music*(1-.52*duck[:,None]) + effects*(1-.51*duck[:,None])
    mix = bed*(1.16 if voices else 1.72)+narration[:,None]
    mix = .89*np.tanh(mix/.89)
    mix[-1440:] *= np.linspace(1,0,1440)[:,None]
    with wave.open(str(path),'wb') as out:
        out.setparams((2,2,SR,0,'NONE',''))
        out.writeframes((mix*32767).astype('<i2').tobytes())
