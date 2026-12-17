"""Reversible nine-second experiments; original procedural geometry, no game files."""
from functools import partial
from math import sin, cos, pi, exp
import cairo as ca
from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.visual.art import View, rect, glow, label, poly, WHITE
from whatamicraft.engine.visual.short_scene import draw_shot, frame as short_frame, heading, MINT, GOLD, reveal
from whatamicraft.engine.script.script_writer import VOICE, assets, clip, script
from whatamicraft.engine.script.timeline import SHORT_LENGTH, SHORT_REVEAL as REVEAL, ease
from whatamicraft.engine.sound.short_audio import soundtrack
from whatamicraft.engine.planning.difficulty import check
import whatamicraft.engine.quality.pacing_check as pc
from whatamicraft.engine.sound.quiz_audio import render_quiz_audio
from whatamicraft.engine.script.quiz_cues import build_cues, load_cached_voice
from whatamicraft.engine.visual.quiz_layers import compose_frame as quiz_frame
from whatamicraft.engine.visual.frame_layers import (
    STAGE_IDS,
    compose_frame,
    cube,
    inspect_layers,
    paint_stages,
    stage_backdrop,
    stage_fx,
    stage_overlay,
    stage_subject,
)

HOOK = 'Name this block up close!'


def compile_quiz(card, voice='auto', *, natural=False, take=0, pulse=False, epilogue=None, intro=None):
    """Production Edition 10: cognitive-paced Quiz Snappy (4 Cairo layers + 116 BPM ASMR audio)."""
    checked = check(card)
    voice_wav, voice_cues = (None, None) if voice == 'off' else load_cached_voice(checked['id'])
    cues = build_cues(checked, voice_cues=voice_cues)
    if natural or pulse or epilogue is not None:
        from whatamicraft.engine.script.quiz_cues import natural_profile
        cues = natural_profile(cues, pulse=pulse, card=checked, epilogue=epilogue)
    cues['animation_key'] = checked['id'] + (f':take{take}' if take else '')
    rep = pc.validate_cues(cues)
    if not rep.ok:
        raise ValueError('Falló el control de ritmo cognitivo: ' + '; '.join(rep.failures))
    meta = dict(
        edition=10,
        library_sfx=[],
        style='natural-pulse' if pulse else 'natural' if cues.get('natural') else 'quiz',
        animation_key=cues['animation_key'],
        epilogue=cues.get('epilogue'),
        epilogue_id=cues.get('epilogue_id'),
        seconds=int(cues['total']),
        bpm=int(cues['bpm']),
        reveal=cues['reveal'],
        voice='alex-cached' if voice_wav else 'off',
        lines=[tc['text'] for tc in cues['text_cards']],
        shots=[cl['fact'] for cl in cues['clues']],
        cues=cues,
    )
    if intro:
        from whatamicraft.engine.script.intro_specs import retime, title, concept
        from whatamicraft.engine.visual.intro_motion import episode_frame
        from whatamicraft.engine.sound.intro_audio import episode_audio
        updated, delta = retime(cues, intro)
        check_timing = pc.validate_cues(updated)
        if not check_timing.ok:
            raise ValueError('; '.join(check_timing.failures))
        meta.update(cues=updated, seconds=updated['total'], reveal=updated['reveal'],
                    epilogue=updated.get('epilogue'), intro_id=intro, intro_concept=concept(intro), intro_title=title(intro),
                    intro_seconds=updated['clue1'], lines=[c['text'] for c in updated['text_cards']])
        return (partial(episode_frame, original=cues, delta=delta, recipe=intro, card=checked),
                partial(episode_audio, original=cues, delta=delta, recipe=intro,
                        voice_wav=voice_wav, meta=meta)), meta
    return (
        partial(quiz_frame, card=checked, cues=cues),
        partial(render_quiz_audio, cues=cues, voice_wav=voice_wav, sfx_log=meta['library_sfx']),
    ), meta


def compile_short(card, voice):
    rows, lines = script(check(card))
    clips = assets(card, voice)
    meta = dict(edition=8, seconds=SHORT_LENGTH, reveal=REVEAL, voice=VOICE if clips else 'off',
                lines=lines, shots=[row['fact'] for row in rows])
    return (partial(short_frame, card=card, rows=rows, lines=lines),
            partial(soundtrack, card=card, rows=rows, voices=clips)), meta

def setup(card, mode):
    rows, lines = script(check(card))
    if mode == 'macro':
        return rows, [HOOK, lines[0], lines[1], lines[-1]]
    if card['id'] != 'magma_block':
        raise ValueError('Por ahora, dive y duel requieren magma_block')
    if mode == 'dive':
        return rows, ['Wait! Why am I sinking?', *lines[1:]]
    if mode == 'duel':
        return rows, ['Which block pulls you down?', 'Soul sand or magma?', 'Lock in your pick!', 'Magma pulls you down!']
    raise ValueError('Formato desconocido')


def compile09(card, voice, mode):
    rows, lines = setup(card, mode)
    paths = tuple(clip(s) for s in lines)
    if voice == 'off' or not all(p.is_file() for p in paths):
        if voice == 'kokoro':
            raise ValueError('Faltan voces 09: '+', '.join(s for s,p in zip(lines,paths) if not p.is_file()))
        paths = ()
    shots = {'dive':[r['fact'] for r in rows], 'duel':['bubbles:down','choice','lock'],
             'macro':['texture',rows[0]['fact'],rows[1]['fact']]}[mode]
    return (partial(frame,card=card,mode=mode,rows=rows,lines=lines),
            partial(soundtrack,card=card,rows=rows,voices=paths,style=mode)), dict(
        edition=9,seconds=9,reveal=REVEAL,voice=VOICE if paths else 'off',lines=lines,
        shots=shots,visual_format=mode,hook=lines[0],environment=mode,
        difficulty={'macro':'progressive','duel':'binary','dive':'open'}[mode],audio='pulse-'+mode)


def backdrop(c,t,mode):
    water = mode != 'macro'
    g = ca.LinearGradient(0,0,0,1920)
    g.add_color_stop_rgb(0,*((.025,.31,.46) if water else (.13,.045,.19)))
    g.add_color_stop_rgb(.72,.018,.032,.10)
    g.add_color_stop_rgb(1,.035,.02,.09)
    c.set_source(g);c.paint()
    tint = '36ecff' if water else 'ff7358'
    glow(c,520,870,830,tint,.22)
    for j in range(8):
        x = j*217-360+58*sin(t+j)
        c.set_source_rgba(.52,.95,1,.042 if water else .016)
        c.move_to(x,0);c.line_to(x+70,0);c.line_to(x+480,1760);c.line_to(x+80,1760);c.fill()
    for i in range(76):
        x=(i*337+28*sin(2*t+i))%1080
        y=(i*733-t*(82+i%5*50))%1920
        r=3+i%9
        if water:
            c.set_source_rgba(.5,.94,1,.18+i%3*.06);c.set_line_width(2)
            c.arc(x,y,r,0,2*pi);c.stroke()
        else:
            rect(c,x,y,r,r,tint,.22+.14*sin(4*t+i))


def cube(c,mat,x,y,size,angle):
    View(c,x,y,size,angle,.36).block(mat,0,0,0)


def duel(c,t,card):
    won = t>=REVEAL
    label(c,'Which block',515,312,96,WHITE,811,15)
    label(c,'pulls you down?',515,425,109,GOLD,865,16)
    for i,(mat,name,tint) in enumerate([('mix:soul_sand','SOUL SAND',MINT),(appearance_key(card),'MAGMA', 'ff9365')]):
        x = 288+450*i
        y = 930+28*sin(4*t+i*pi)+(-1 if not i else 1)*(132*ease((t-6.8)/.45) if won else 0)
        beat=exp(-4*max(0,t-2-.65*i)) if t>=2+.65*i else 0
        glow(c,x,y,320+75*beat,tint,.54+.32*beat)
        for j in range(16):
            z=(j*101+t*(210 if not won else (420 if not i else -420)))%540
            rect(c,x+145*sin(j*12.7),y+270-z,10,10,tint,.48)
        cube(c,mat,x,y,248+44*beat+56*exp(-4*t)*sin(11*t)+16*sin(4*t+i),.62+.32*sin(t*2+i),)
        label(c,'AB'[i],x,615,100,tint,300,14)
        label(c,name,x,1300,62,tint,396,10)
    if 4<=t<REVEAL:
        label(c,str(3-int(t-4)),515,622,102,GOLD,120,12)
    label(c,'B  /  MAGMA BLOCK' if won else 'A  or  B?' if t<4 else 'LOCK IN YOUR PICK',512,1480,79,GOLD,824,14)
    if won:
        label(c,'UP',286,1084,54,WHITE,310,10)
        label(c,'DOWN',742,784,54,WHITE,310,10)


def lens(c,t,card):
    x,y=518,928
    r=379+14*sin(4*t)
    glow(c,x,y,555,'ff985a',.41)
    c.save();c.arc(x,y,r,0,2*pi);c.clip()
    cube(c,appearance_key(card),x+125*sin(t*3),y+120,2100-840*ease(t/2),.32+.39*t)
    c.restore()
    for i in range(48):
        a=2*pi*i/48+t*.27
        c.set_line_width(7 if i%4==0 else 3);c.set_source_rgba(1,.85,.54,.9)
        for d in (r+13,r+23+(i%4==0)*19):c.line_to(x+d*cos(a),y+d*sin(a))
        c.stroke()
    label(c,'NAME THE',515,292,86,WHITE,806,14)
    label(c,'BLOCK',515,420,137,GOLD,800,17)
    label(c,'CLUE 1   /   TEXTURE',515,1450,63,MINT,731,10)


def paint(c,t,card,mode,rows,lines):
    paint_stages(c,t,card,mode,rows,lines)


def frame(t,w=1080,*,card,mode,rows,lines,until=None):
    return compose_frame(t,w,card=card,mode=mode,rows=rows,lines=lines,until=until)
