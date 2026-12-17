"""Shot plugin contract: each action module declares its draw function, cues and theme."""
from dataclasses import dataclass
from typing import Callable, Iterable, Optional


@dataclass(frozen=True)
class Shot:
    """Everything the engine needs to know about one reusable action.

    ``draw(c, u, row, mat)`` renders a frame at time ``u`` (seconds within the shot).
    ``cues(row)`` returns ``(t, kind, variant)`` audio events in shot-local seconds
    so animation and sound share one source of truth. ``theme`` drives the quiz
    backdrop and ``natural`` marks shots that understand ``row['dt']``/``duration``.
    """
    name: str
    draw: Callable
    cues: Optional[Callable[[dict], Iterable[tuple]]] = None
    theme: str = 'neutral'
    natural: bool = False
