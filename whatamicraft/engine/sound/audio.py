"""Original stereo score and effect synthesis. No samples or network access."""
import numpy as np
import wave
from whatamicraft.engine.script.timeline import LENGTH, HITS, REVEAL
SR = 48000


def soundtrack(path, plan=None, controls=None):
    solar=controls is not None
    rng = np.random.default_rng(106)
    bus = np.zeros((LENGTH * SR, 2))

    def add(start, x, vol, pan=0):
        a = round(SR * start)
        k = min(len(x), len(bus) - a)
        v = x[:k] * np.minimum(1, np.arange(k)[::-1] / 300)
        bus[a:a + k] += vol * v[:, None] * np.sqrt([1 - pan, 1 + pan])

    def clock(l):
        return np.arange(round(SR * l)) / SR

    def osc(f, t):
        return np.sin(2 * np.pi * f * t)

    def tone(f, t, partials):
        return sum((a * osc(f * h, t) * np.exp(-b * t) for h, a, b in partials))

    def noise(t):
        return rng.standard_normal(len(t))
    t = clock(1.6)
    for i, hits in enumerate(HITS if plan is None else []):
        for j, b in enumerate(hits):
            if i == 0:
                phase = 59 * t + 3.9 * (1 - np.exp(-t * 37))
                x = (np.tanh(1.8 * osc(1, phase)) + 0.28 * osc(2, phase)) * np.exp(-t * 10) + 0.2 * noise(t) * np.exp(-t * 200)
                vol = 0.76
            elif i == 1:
                x = tone(196, t, [(1, 0.65, 4.6), (2, 0.46, 6), (3, 0.33, 7.5), (4.005, 0.21, 8), (6, 0.1, 12), (9, 0.06, 18)]) + 0.077 * noise(t) * np.exp(-t * 95)
                x += tone(196.8, t, [(1, 0.28, 5), (3, 0.08, 9)])
                vol = 0.52
            else:
                x = tone(1567.98, t, [(1, 0.6, 3.5), (1.002, 0.22, 4), (2.69, 0.25, 7.7), (4.12, 0.13, 12), (5.44, 0.055, 18)])
                vol = 0.4
            v = vol * (0.78 if j % 3 == 1 else 1) * (0.8 if b >= REVEAL else 1)
            add(b, x * (1 - np.exp(-t * 1250)), v, 0 if b < REVEAL else [0, -0.35, 0.35][i])
            if i:
                add(b + 0.1875, x, 0.12 * v, (-1) ** j * 0.5)
    if solar:
        # Marker times come from the same sampled motion as the on-screen gauge.
        for offset,idx,delay in [(3,1,0),(6,2,0),(10.5,2,.16)]:
            last=round(controls[idx](0)[3]*10)
            for frame in range(1,90):
                value=round(controls[idx](frame/30)[3]*10)
                if value>last:
                    start=offset+delay+frame/30
                    semis=[0,2,4,7,9,12,14,16,19,21][value-1]
                    f=293.665*2**(semis/12)
                    add(start,tone(f,t,[(1,.68,10),(2,.19,16),(3,.085,24)])*np.minimum(1,t*370),.34,.06*(value-5))
                last=value
        for start in (6.46,11.12):
            add(start,(noise(t)*.36+osc(1,425*t-550*t*t))*np.exp(-22*t),.37)
        for start in (0.14,.27,.42,.8,1.16,1.42,1.88,2.12,2.46):
            add(start,noise(t)*np.exp(-72*t),.13,-.43)
        for j in range(28):
            if 18<=j<21:continue
            b=j*.5
            bass=[73.42,87.31,98,110,87.31,98,98][j//4]
            add(b,(osc(bass,t)+.4*osc(2*bass,t))*np.exp(-6*t)*np.minimum(1,75*t),.28)
            add(b,osc(1,56*t+3.8*(1-np.exp(-36*t)))*np.exp(-13*t),.53)
            if j<6:
                add(b+.25,osc(587.33,t)*np.exp(-14*t)*np.minimum(1,350*t),.13)
    elif plan is not None:
        from whatamicraft.engine.script.timeline import cues
        # Program the sparse bass groove separately from the sound of the machine.
        for j in range(27):
            if j in (18, 19, 20):
                continue
            b = j * 0.5
            if j % 2 == 0 or j == 21:
                wavelet = osc(1, 54 * t + 2.5 * (1 - np.exp(-36 * t)))
                add(b, wavelet * np.exp(-t * 11), 0.58)
            f = [196, 293.66, 392, 493.88, 440, 293.66][j % 6]
            pluck = tone(f, t, [(1, 0.68, 7), (2, 0.28, 8), (3, 0.21, 11)])
            add(b + 0.25, pluck * np.minimum(1, 240 * t), 0.128, (-1) ** j * 0.36)
        if 'id' in plan:
            from whatamicraft.engine.sound.sound_cues import events as cues
        for start, effect, *number in cues(plan):
            if effect.startswith('note_'):
                f=293.665*2**(number[0]/12)
                mode=effect[5:]
                if mode=='bit':
                    x=sum(osc(f*h,t)/h for h in (1,3,5,7,9,11))*np.exp(-6*t)
                else:
                    base,partials={
                        'vibes':(1,[(1,.95,5),(3.99,.4,11),(9.11,.21,19)]),
                        'chime':(4,[(1,.65,3.9),(1.006,.35,3),(2,.22,5)]),
                        'bell':(4,[(1,.73,4),(2.69,.33,7),(4.12,.18,12)]),
                        'strings':(.5,[(1,.87,5),(2,.51,7),(3,.24,9),(4,.17,11)])
                    }[mode]
                    x=tone(f*base,t,partials)
                add(start,x*np.minimum(1,400*t),.49)
                continue
            if effect in ('plink','ding'):
                j=number[0]
                f=293.665*2**([0,2,4,7,9,12,14,16,19][j]/12)
                bell=effect=='ding'
                envelope=np.minimum(1,t*520)*np.exp(-(5 if bell else 17)*t)
                add(start,(osc(f,t)+.32*osc(f*2,t)+.14*osc(f*3,t))*envelope,.37 if bell else .26,.04*(j-4))
                continue
            if effect in ('swish','ember','splash','impact'):
                u=clock(.57)
                n=noise(u)
                if effect=='impact':
                    add(start,osc(1,66*u+5*(1-np.exp(-39*u)))*np.exp(-13*u),.75)
                    add(start,n*np.exp(-23*u),.32)
                elif effect=='splash':
                    add(start,n*np.exp(-8*u),.27)
                    for j in range(6):
                        add(start+.052*j,osc(1,(400+90*j)*u+750*u*u)*np.exp(-20*u),.23,(j-3)/6)
                elif effect=='swish':
                    soft=np.convolve(n,np.ones(14)/14,'same')*np.sin(np.pi*u/.57)**2
                    add(start,soft,.38,(-1)**number[0]*.25)
                else:
                    add(start,n*np.exp(-45*u),.16,-.3)
                continue
            if effect == 'jump':
                n = number[0]
                # A pitched, damped rubber sound, lighter on each landing.
                u = clock(0.44)
                phi = (177 + 55 * n) * u + 76 * u ** 2 + 6 * np.sin(28 * u) * np.exp(-7 * u)
                chirp = (osc(1, phi) + 0.37 * osc(2, phi)) * (1 - np.exp(-180 * u)) * np.exp(-7 * u)
                add(start, chirp, 0.37 * 0.82 ** n)
                add(start, osc(1, 78 * u + 2.7 * (1 - np.exp(-75 * u))) * np.exp(-24 * u), 0.51 * 0.85 ** n)
                continue
            forward = effect == 'up'
            u = clock(0.4)
            f0, slope = (112, 275) if forward else (246, -190)
            motor = osc(1, f0 * u + slope * u * u) + 0.32 * osc(3, f0 * u + slope * u * u)
            friction = np.convolve(noise(u), np.ones(8) / 8, mode='same')
            add(start, (0.19 * motor + 0.38 * friction) * np.sin(np.pi * np.minimum(1, u / 0.28)) ** 2, 0.77)
            add(start + 0.28, (0.38 * noise(t) + osc(133, t) + 0.44 * osc(319, t)) * np.exp(-33 * t), 0.39)
            if forward:
                add(start + 0.31, tone(880, t, [(1, 0.55, 12), (2, 0.31, 17)]) * np.minimum(1, t * 260), 0.29, 0.2)
    # Quiet music underneath the three sound clues
    for j, f in enumerate([98, 77.782, 87.307, 98, 98, 87.307, 77.782, 87.307, 98]):
        start = [0, 1.5, 3, 4.5, 6, 7.5, 10.5, 11.5, 12.5][j]
        for h in (1, 2, 3, 6):
            x = osc(f * h, t) * np.minimum(1, 16 * t) * np.exp(-t * 1.9)
            add(start, x, 0.119 / h ** 0.45, (-1) ** h * 0.3)
        for k, r in enumerate([2, 3, 4, 6]):
            add(start + 0.375 * k, osc(f * r, t) * np.exp(-t * 10) * np.minimum(1, 240 * t), 0.053, (-1) ** k * 0.47)
    for n in range(54):
        if 35 <= n < 42:
            continue
        x = noise(t)
        add(0.25 * n, np.diff(x) * np.exp(-65 * t[:-1]), 0.049 if n % 2 else 0.018, 0.28)
        if n % 4 == 2:
            add(0.25 * n, (0.45 * noise(t) + 0.38 * osc(220, t)) * np.exp(-24 * t), 0.155, -0.22)
    for b in (3, 6, 9, 10.5, 14):
        u = clock(0.48)
        env = np.exp(-((u - 0.32) / 0.107) ** 2)
        x = np.convolve(noise(u), np.ones(12) / 12, mode='same')
        add(b - 0.39, (x + 0.21 * osc(94 + 291 * u, u)) * env, 0.32)
    for b in (9, 9.5, 10):
        add(b, tone(784, t, [(1, 0.67, 18), (2, 0.35, 24), (3, 0.14, 30)]) + 0.38 * noise(t) * np.exp(-t * 130), 0.42)
    for j, f in enumerate([392, 493.88, 587.33, 784, 987.77, 1174.66, 1567.98]):
        add(10.5 + 0.063 * j, tone(f, t, [(1, 0.65, 5), (2, 0.13, 9)]), 0.22, j / 6 - 0.5)
    bus = np.tanh(bus * (1.42 if plan is None else (1.73 if solar else 1.94))) * 0.67
    bus[-720:] *= np.linspace(1, 0, 720)[:, None]
    with wave.open(str(path), 'wb') as wav:
        wav.setparams((2, 2, SR, 0, 'NONE', ''))
        wav.writeframes((bus * 32767).astype('<i2').tobytes())
