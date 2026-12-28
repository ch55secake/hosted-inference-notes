"""Passive lexical labels and exact overlapping timer calculations. No execution."""
from collections import Counter
from dataclasses import dataclass,field
from fractions import Fraction
import re

LEAD=re.compile(r'\A\s*(?:/(?:usr/)?bin/)?sleep[ \t]+([0-9]{1,7})(?:\.([0-9]{1,6}))?([smh]?)[ \t]*(;|\r?\n|&&|\Z)')
OTHER=re.compile(r'(?<![\w-])(?:u?sleep|time\.sleep)\b')
BROAD=re.compile(r'\b(sleep|usleep|wait|poll|watch|tail -f)\b')
LABELS=[
 ('date',r'^(?:/bin/)?date(?:[ \t]+-u)?$'),
 ('remote',r'\b(?:gh|curl|wget|ssh|rsync|scp)\b'),
 ('process',r'\b(?:pgrep|pidof|ps|jobs|kill -0)\b'),
 ('file',r'\b(?:ls|tail|head|stat|test -[efs]|cat|wc|grep|rg|find)\b'),
 ('runtime',r'\b(?:python[0-9.]*|node|bun|deno|nix|uv)\b'),
 ('version',r'\b(?:git|nova)\b')]

def category(s):
    if not s:return 'bare'
    for tag,pattern in LABELS:
        if re.search(pattern,s):return tag
    return 'unclear'

@dataclass(frozen=True,slots=True)
class Mark:
    wanted_us:int
    kind:str
    suffix:str=field(repr=False)
    operator:str=''

def leading(command):
    if type(command)is not str or len(command)>65536 or '\0'in command:return
    p=LEAD.match(command)
    if not p:return
    whole,part,unit,op=p.groups()
    delay=(int(whole)*10**6+int((part or '').ljust(6,'0')))*{'':1,'s':1,'m':60,'h':3600}[unit]
    rest=command[p.end():].strip()
    if not delay or (op=='&&' and not rest) or rest.startswith(('&',';','|')):return
    if OTHER.search(rest):return
    return Mark(delay,category(rest),rest,op)

def valid_ticks(stream,finish,delays):
    if (type(stream)is not int or len(finish)!=len(delays)
        or not all(type(v)is int and v>=0 for v in (stream,*finish,*delays))
        or any(d>c for c,d in zip(finish,delays))):
        raise ValueError('invalid batch')

def removable(stream,finish,delays):
    """Advance all selected finishes by their assigned amount. Same units throughout."""
    valid_ticks(stream,finish,delays)
    before=max([stream,*finish])
    after=max([stream,*[c-d for c,d in zip(finish,delays)]])
    return before-after

def uniform(stream,finish,delays):
    """Exact expected reduction given independent continuous uniform advances.

    Each advance is uniform on [0, delay]. A zero advance keeps that finish fixed.
    All inputs are nonnegative integers. Only the improvements before the stream
    or an unrecoverable parallel sibling reaches the original maximum can matter.
    """
    gain=removable(stream,finish,delays)
    if not gain:return Fraction(0)
    end=max(finish)
    cuts=sorted({0,gain}|{end-c for c in finish if 0<end-c<gain})
    result=Fraction(0)
    for left,right in zip(cuts,cuts[1:]):
        poly=[Fraction(1)]
        for c,d in zip(finish,delays):
            gap=end-c
            if gap>left:continue
            if d<=0:raise ValueError('fixed boundary')
            coeff=[Fraction(0)]*(len(poly)+1)
            for i,z in enumerate(poly):
                coeff[i]+=z*Fraction(d+gap,d)
                coeff[i+1]-=z/d
            poly=coeff
        result+=sum(z*(right**(i+1)-left**(i+1))/(i+1) for i,z in enumerate(poly))
    if not 0<=result<=gain:raise ValueError('bad expectation')
    return result
