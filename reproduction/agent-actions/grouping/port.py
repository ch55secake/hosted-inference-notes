"""Development choices on two public client families. Numerical probes only."""
from panels import Point

def adjusted(name,p:Point):
    a=p.before
    if name=='astra_63':return a.output+a.text+11*a.tools+3
    if name in ('sonnet_56','opus_56'):return a.output+(7*a.text+2)//5+20*a.tools+4
    raise ValueError('family')
