"""Primary poses sampled by episode time; shared by Snappy and Natural."""
from dataclasses import dataclass
from math import sin, pi
from whatamicraft.engine.visual.animation_life import Acting, acting, ease, signature


@dataclass(frozen=True)
class Swim:
    x: float
    y: float
    yaw: float
    roll: float
    face: Acting


def swim(key, seconds, duration, up=False, *, pulse=False):
    """Nonzero entry velocity, stronger mid-current, soft arrival without a hold."""
    p = max(0., min(1., seconds / duration))
    if pulse:
        # Front-load the effort without clipping the end or parking the duck.
        p += .16*p*(1-p)
        seconds *= 1.10
    a, b, c, _ = signature(key)
    travel = .43*p + .57*ease(p)
    effort = sin(pi*p)**2
    force = 1 if up else -1
    turn = sin((1.7 + .35*b)*pi*p + a*2*pi)
    x = 502 + (8 + 11*c)*turn
    y = 791 + 266*(1-travel if up else travel)
    face = acting(key, seconds, p, effort)
    return Swim(x, y, -.39 + .16*turn + face.lean,
                force * (.035*turn + .046*effort*sin(seconds*4)), face)


def cube_pose(key, seconds):
    """Slow weight transfer around the center. No zoom pulse or camera shake."""
    a, b, c, d = signature(key)
    angle = seconds*(1.37+.18*a) + b*.62
    return 915 + (9+5*c)*sin(angle+.51), .46+(.17+.05*d)*sin(angle)


def handoff(seconds, *, pulse=False):
    """Lift a toasted marshmallow in an arc; the small duck reacts after arrival."""
    if pulse:
        seconds += .34*ease((seconds-.2)/2.75)
    give = ease((seconds-1.52)/1.33)
    joy = ease((seconds-2.82)/.49)
    return give, joy, 509+146*give, 798+63*ease(seconds/.64)+139*give-62*sin(pi*give)


def trajectory(t, hits, heights, first):
    """Parabolic bounce height sampled directly in seconds for any elastic block."""
    if t < hits[0]:
        return first * (1 - (t / hits[0]) ** 2)
    for start, end, high in zip(hits, hits[1:], heights):
        if t < end:
            p = (t - start) / (end - start)
            return 4 * high * p * (1 - p)
    return 0.0
