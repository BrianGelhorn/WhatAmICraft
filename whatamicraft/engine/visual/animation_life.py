"""Secondary acting. Pure samples in seconds, never frame counters or global RNG."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import blake2s
from math import cos, pi, sin


@lru_cache(maxsize=256)
def signature(key):
    """Bounded variations shared by all workers and preview resolutions."""
    return tuple(n / 255 for n in blake2s(key.encode(), digest_size=4).digest())


def ease(x):
    x = max(0., min(1., x))
    return x**3 * (10 + x * (6*x - 15))


@dataclass(frozen=True)
class Acting:
    lean: float
    wings: float
    blink: float
    breath: float


def acting(key, seconds, phase, effort=0.):
    """The wings follow effort. Eyes close once, never at a scene boundary."""
    a, b, c, d = signature(key)
    beat = seconds * (8.2 + b * 2.1) + 2*pi*a
    blink_time = (.32 + .34*c) if ':baby' not in key else .77
    blink = ease(1 - abs(phase - blink_time) / .032)
    return Acting(.045 * sin(beat*.42) + .075 * effort * sin(beat-.42),
                  (.11 + .68*effort) * (.5 - .5*cos(beat)), blink,
                  .035*sin(seconds*(3.35 + d*.65) + 2*pi*b))
