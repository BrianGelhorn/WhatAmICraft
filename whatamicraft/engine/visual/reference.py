"""Reference solutions to the three prompts in jobs.py, clock in seconds."""
from whatamicraft.engine.script.timeline import ease
def torch(t):
    near=ease((t-.1)/1.)-ease((t-2)/.9)
    return 0,near,0,0
def dawn(t):
    light=ease((t-.25)/2.1)
    return light,0,0,light
def flip(t):
    mode=ease((t-.3)/.3)
    day=1-ease((t-.85)/1.8)
    return day,0,mode,day*(1-mode)+(1-day)*mode
CONTROLS=(torch,dawn,flip)
