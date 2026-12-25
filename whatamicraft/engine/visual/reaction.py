"""Hook B: lead with a reaction, reveal the actual first action, never a texture."""
from math import sin
import cairo as ca
from whatamicraft.engine.visual.art import label, rect, glow, WHITE
from whatamicraft.engine.visual.intro_motion import bird, ramp, X, GOLD
from whatamicraft.engine.visual.quiz_layers import compose_frame, stage_backdrop, stage_subject, stage_overlay, stage_fx


def opening(t, w, card, cues):
    frame = ca.ImageSurface(ca.FORMAT_ARGB32, w, w*16//9)
    c = ca.Context(frame)
    c.scale(w/1080, w/1080)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    first = cues['clue1']
    beat = min(1., first/3)
    i = 30*t/beat
    out = ramp(i, 8, 29)
    look = ramp(i, 18, 33)*(1-ramp(i, 39, 52))
    fade = ramp(t, first-.32, first)
    # Start the exact scene that the audience will continue watching.
    span = cues['clue2_bridge']-first
    when = first + .06*span*ramp(t, .32*beat, first)
    story = cues
    stage_backdrop(c, when, card, story)
    if out:
        c.save()
        c.translate(0, 95*(1-fade))
        c.translate(540,920)
        zoom=1+.105*(1-fade)*ramp(i,29,74)
        c.scale(zoom,zoom)
        c.translate(-540,-920)
        c.push_group()
        stage_subject(c, when, card, story)
        c.pop_group_to_source()
        c.paint_with_alpha(out)
        c.restore()
    glow(c, 510, 945, 720, '53dcff', .48*(1-out))
    for j in range(23):
        xx = 1100-(j*193+i*96)%1510
        rect(c,xx,170+j*69,75+(j*79)%248,5+j%4,'e1ffff',.58*(1-out))
    c.save()
    c.push_group()
    size = (1120-880*out)*(1+.017*sin(i*.43))
    c.translate(512-287*out,1730-235*out+9*sin(i*.25))
    c.rotate(-.14*(1-out)+.08*look)
    c.translate(-X,0)
    bird(c,i,0,size,-.17-.27*out,.68,1-.55*ramp(i,41,63),1,
         ramp(i,18,20)*(1-ramp(i,20,23)),0,look)
    c.pop_group_to_source()
    c.paint_with_alpha(1-fade)
    c.restore()
    if i>36:
        c.push_group()
        label(c,'WHAT BLOCK',518,230,105,GOLD,870,15)
        label(c,'MAKES THIS POSSIBLE?',518,348,77,WHITE,882,13)
        c.pop_group_to_source()
        c.paint_with_alpha(ramp(i,36,45)*(1-fade))
    return frame


def reaction_frame(t,w,*,card,cues):
    last = cues['total']-1/30
    if t>=last-1e-6:
        return opening(0,w,card,cues)
    if t<cues['clue1']:
        return opening(t,w,card,cues)
    if t>=cues['clue2_bridge']:
        if t<last-.37:
            return compose_frame(t,w,card=card,cues=cues)
        frame = compose_frame(t,w,card=card,cues=cues,until='overlay')
        ctx = ca.Context(frame)
        ctx.set_source_surface(opening(0,w,card,cues))
        ctx.paint_with_alpha(ramp(t,last-.30,last))
        return frame
    # Keep the headline and score on the true clock. Only retime the action.
    first, stop = cues['clue1'], cues['clue2_bridge']
    p = (t-first)/(stop-first)
    phase = .06 + .94*p
    if cues['clues'][0]['action']=='fall':
        # Suspense while the floor splits, then contact on the final stressed word.
        impact = cues['clue1_end']-.55
        if first+.3 < impact < stop:
            phase = (.06+(.373333-.06)*(t-first)/(impact-first) if t<impact else
                     .373333+.626667*(t-impact)/(stop-impact))
    frame = ca.ImageSurface(ca.FORMAT_ARGB32,w,w*16//9)
    c = ca.Context(frame)
    c.scale(w/1080,w/1080)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    stage_backdrop(c,t,card,cues)
    c.save()
    c.translate(540,920)
    z = 1+.085*sin(3.14159*p)
    c.scale(z,z)
    c.translate(-540,-920)
    stage_subject(c,first+(stop-first)*phase,card,cues)
    c.restore()
    stage_fx(c,t,card,cues)
    stage_overlay(c,t,card,cues)
    return frame
