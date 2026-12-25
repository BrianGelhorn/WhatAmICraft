"""Reusable Alex cue + original score. No TTS/network. Missing SFX are synthesized."""
from pathlib import Path
import hashlib, io, json, os, wave
import numpy as np
from whatamicraft.engine.script.intro_specs import CONTACTS, NOTES, parts, cue_time
from whatamicraft.engine.sound.quiz_audio import _load_voice_48k, render_quiz_audio

SR = 48000
BANK = Path(__file__).resolve().parents[3]/'local/audio/edwin-arenas/intros'
VOICE = Path.home()/'.local/share/whatamicraft/narration/alex/slime_block/standard-timed.wav'


def sample(key):
    if os.environ.get('WAC_SFX') in ('off','synth'):
        return None
    try:
        anchor, sha = json.loads((BANK/'index.json').read_text())[key]
        raw = (BANK/(key+'.wav')).read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            return None
        with wave.open(io.BytesIO(raw)) as w:
            if w.getparams()[:3] != (1,2,SR) or not 0<=anchor<w.getnframes()<=SR:
                return None
            return np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float),anchor
    except (OSError,ValueError,KeyError,EOFError,TypeError,wave.Error):
        return None


def _opening_voice(path, n, clue1):
    # Keep the episode's own recording. Split only in the measured pause.
    with wave.open(str(path)) as wav:
        length = round(SR * wav.getnframes() / wav.getframerate())
    x = _load_voice_48k(path, length)
    end = min(len(x), round(clue1*SR))
    window = SR//50
    if end < window:
        raise ValueError('Alex: intro sin pausa verificable.')
    # Choose the last 20ms of silence before the first clue, not a fixed duration.
    for b in range(end, max(window-1, end-SR//2), -SR//200):
        if np.max(np.abs(x[b-window:b])) <= .009:
            break
    else:
        raise ValueError('Alex: no hay una pausa segura antes de la pista 1.')
    if b > n and np.any(np.abs(x[max(0,n-720):b]) > .009):
        raise ValueError('Alex: la intro no entra sin recortar la voz.')
    voice = np.zeros(n)
    voice[:min(n,b)] = x[:min(n,b)]
    return voice


def compose_intro(recipe, duration, *, narrated=True, voice_path=None, clue1=None):
    family, ending, tune = parts(recipe)
    n = round(duration*SR)
    mix = np.zeros((n,2)); events=[]
    rng = np.random.default_rng(401)
    def time(d):return np.arange(round(SR*d))/SR
    def note(f,decay=10,slide=.08,d=.42):
        t=time(d); ph=2*np.pi*f*(t+slide*.015*(1-np.exp(-t/.015)))
        return (np.sin(ph)+.22*np.sin(2*ph)*np.exp(-16*t))*np.exp(-decay*t)
    def add(at,x,amp,key='',rate=1.,pan=0.):
        pair=sample(key) if key else None
        offset=0
        if pair is not None:
            x,anchor=pair
            x=np.interp(np.arange(0,len(x)-1,rate),np.arange(len(x)),x)
            offset=round(anchor/rate)
            events.append({'at':round(at,4),'id':key,'source':'edwin-arenas'})
        x=x-x.mean(); fade=min(48,len(x)//3);end=min(470,len(x)//3)
        x[:fade]*=np.linspace(0,1,fade);x[-end:]*=np.linspace(1,0,end)
        start=round(at*SR)-offset; a=max(0,start);b=min(n,start+len(x))
        if a<b:mix[a:b]+=x[a-start:b-start,None]*(amp/max(1e-6,abs(x).max()))*np.sqrt([1-pan,1+pan])
    from whatamicraft.engine.script.intro_specs import STORIES, RETIRED
    if family in RETIRED: raise ValueError('Intro retirada')
    if family in STORIES:
        from whatamicraft.engine.sound.sfx_library import Foley
        bank=Foley(recipe)
        r=np.random.default_rng(48)
        def fx(slot,frame,amp,hz):
            at=cue_time(frame,duration);pair=bank.pick(slot,at)
            if pair is None:add(at,note(hz,16,.46),amp)
            else:add(*pair,amp)
        t=time(duration)
        base={'mine':146.83,'parcel':164.81,'hatch':130.81,'catch':110}[family]
        bed=.049*np.sin(2*np.pi*base*t)+.027*np.sin(3*np.pi*base*t)+.014*np.cos(4*np.pi*base*t)
        mix+=(bed*np.minimum(1,t*9))[:,None]
        if family=='mine':
            for j,f in enumerate((8,28,50)):
                t=time(.18)
                add((f-6)/30,np.convolve(r.normal(size=len(t)),np.ones(17),'same')*np.sin(np.pi*t/.18)**2,.084)
                t=time(.35);hz=[673,824,1040][j]
                rock=np.sin(2*np.pi*(118*t+1.5*(1-np.exp(-55*t))))*np.exp(-25*t)
                rock+=.49*np.sin(2*np.pi*hz*t)*np.exp(-19*t)+.38*np.sin(2*np.pi*hz*2.71*t)*np.exp(-51*t)+r.normal(size=len(t))*.63*np.exp(-70*t)
                add(f/30,rock,.31+.034*j,pan=.21)
                for k in range(4 if j<2 else 19):
                    t=time(.18);at=(f+r.uniform(.3,7+4*j))/30
                    chip=(.5*r.normal(size=len(t))+np.sin(2*np.pi*r.uniform(111,680)*t))*np.exp(-r.uniform(32,76)*t)
                    add(at,chip,r.uniform(.039,.108),pan=r.uniform(-.44,.44))
            t=time(.82);add(53/30,np.sin(2*np.pi*(180*t+265*t*t))*np.sin(np.pi*t/.82)**1.5,.054)
        elif family=='parcel':
            fx('motion',11,.16,348);add(20/30,note(81,11,3),.29)
            add(33/30,note(152,18,1.7),.15)
            t=time(.28);add(39/30,r.normal(size=len(t))*np.sin(np.pi*t/.28)**3,.087)
            add(50/30,note(548,17,1),.23,'194145b0336d',.88)
        elif family=='hatch':
            for j,f in enumerate((9,27,40,47)):
                t=time(.16)
                crack=(.68*r.normal(size=len(t))+np.sin(2*np.pi*(880+170*j)*t))*np.exp(-38*t)
                add(f/30,crack,.15+.045*j,pan=.23)
            add(55/30,note(632,18,.45),.22,'5641f7ea5cf8',.86)
        elif family=='catch':
            add(17/30,note(467,18,-.7),.165,'5641f7ea5cf8',.76)
            add(34/30,note(588,18,-.5),.18,'5641f7ea5cf8',1.03)
            fx('water',50,.285,270)
        events.extend(bank.used)
        for k,(frame,hz) in enumerate(zip(CONTACTS,NOTES[tune])):
            at=cue_time(frame,duration);hz*=2;t=time(.85);a=2*np.pi*hz*t
            add(at,(np.sin(a)+.37*np.sin(a*2.002)+.17*np.sin(a*3.97)*np.exp(-9*t))*np.exp(-5.3*t),.345,pan=.11*(k-1))
            add(at,np.sin(2*np.pi*(hz/4*t+.82*(1-np.exp(-46*t))))*np.exp(-11*t),.21)
        add(cue_time(111,duration),note(822,16,.45),.295,'7b42cd35e4ac',{'heart':1.04,'stars':1.18,'crown':.94}[ending])
        add(cue_time(132,duration),note(440,14,-.2),.21,'d9bd2016d1a8',1.03)
    else:
        add(.054,note(566,23,1.2),.245,'df6f08f2b729',1.04)
        if family=='drop':
            t=time(.18);add(10/30,rng.normal(size=len(t))*np.exp(-45*t),.295);add(10/30,note(103,18,2),.222)
        elif family=='balloon':add(16/30,note(729,22,-.6),.32,'5641f7ea5cf8',.81)
        elif family=='portal':
            t=time(.65);add(.1,np.sin(2*np.pi*(168*t+520*t*t))*np.sin(np.pi*t/.65),.121)
        else:add(10/30,note(429,12,-.65),.197,'194145b0336d',.83)
        add(.765,note(579,21,.72),.19,'d9bd2016d1a8',1.04)
        t=time(.71);u=t/.71;hz=880*(1-u)**1.33+251+12*np.sin(2*np.pi*5*t)
        add(.886,np.sin(2*np.pi*np.cumsum(hz)/SR)*np.sin(np.pi*u)**.7,.071)
        for j,h in enumerate([147,110,147,98]):add((j+1)*.545,note(h,10,.35),.090)
        # Quiet pedal under the gaps, never another hit over the final syllables.
        t=time(duration);bed=.044*np.sin(2*np.pi*146.83*t)+.021*np.sin(2*np.pi*220*t)
        mix+=bed[:,None]*np.minimum(1,t*7)[:,None]
        for j,(frame,hz) in enumerate(zip(CONTACTS,NOTES[tune])):
            at=cue_time(frame,duration)
            add(at,note(hz,7.2),.23-.016*j);add(at,note(89+11*j,13,2.3),.29-.074*j)
            add(at+.045,note(hz*2,9,-.4),.291-.012*j,'194145b0336d',hz/375,pan=(j-1)*.09)
        add(cue_time(126,duration),note(822,16,.45),.33,'7b42cd35e4ac',1.055 if ending=='heart' else 1.19)
        add(cue_time(136,duration),note(977,21,-.18),.18,'5641f7ea5cf8',.945)
    if narrated:
        path = voice_path or VOICE
        if clue1 is None:
            clue1 = json.loads(Path(path).with_name('standard-cues.json').read_text())['clue1']
        voice = _opening_voice(path, n, clue1)
        mix+=(1.0 if family in STORIES else 1.04)*voice[:,None]
    mix[-720:]*=np.linspace(1.,0.,720)[:,None]
    return .88*np.tanh(mix*.986/.88),events


def write_pcm(path,pcm):
    with wave.open(str(path),'wb') as w:
        w.setparams((2,2,SR,0,'NONE',''));w.writeframes((pcm*32767).astype('<i2').tobytes())


def episode_audio(path, *, original, delta, recipe, voice_wav, meta):
    _,body=render_quiz_audio(path,original,voice_wav=voice_wav,return_pcm=True,sfx_log=meta['library_sfx'])
    cut=round(original['clue1']*SR)
    opening, log=compose_intro(recipe,original['clue1']+delta,narrated=voice_wav is not None,
                                 voice_path=voice_wav,clue1=original['clue1'])
    for event in meta['library_sfx']:event['at']+=delta
    meta['library_sfx'][:0]=log
    # Bring the original first cue in before contact to preserve its consonant and attack.
    size=round(.11*SR);weight=np.linspace(0,1,size)[:,None]
    opening[-size:]=opening[-size:]*(1-weight)+body[cut-size:cut]*weight
    write_pcm(path,np.concatenate((opening,body[cut:])))
