"""One-switch conditional retention sensitivity, in twentieths of an input unit.
Read-only arithmetic. A 'switch' is a transition of the numerical model.
No plan controls a client or initiates any operation.
"""
from __future__ import annotations
from pathlib import Path
from collections import Counter
from dataclasses import dataclass
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from window_cost import Step
from window import (SHORT,LONG,valid,whole,validate,bands,envelope,ranges,bounds)
RULES=('always','after','elapsed','timer','confirm')
@dataclass(frozen=True,slots=True)
class Change:
    trigger:bool=False
    timed:bool=False

def chain(rows,rule,limit=8192,short=SHORT,long=LONG):
    valid(rule in RULES and whole(limit) and limit>0)
    previous=held=observed=False
    out=[]
    for i,row in enumerate(rows):
        if rule=='always':flag=Change(i==0)
        elif rule=='after':flag=Change(held)
        elif rule=='elapsed':flag=Change(observed)
        else:flag=Change(bool(i and previous.prompt>=limit and (rule=='timer'or held)),True)
        out.append(flag)
        if i:
            drop=previous.prompt-row.read>=limit and row.prompt>=previous.prompt
            held|=drop
            observed|=drop and short<row.event-previous.event<=long
        previous=row
    return tuple(out)
def increment(active,condition,qualifies,row,potential):
    if active:return True,(39*potential if qualifies else 0)-15*row.write
    if condition.trigger and (not condition.timed or qualifies):
        return True,-39*row.read-15*row.write
    return False,0

def at(rows,weights,signals,times,short=SHORT,long=LONG):
    valid(len(rows)==len(times)==len(signals)==len(weights)+1)
    on=False;out=Counter()
    for i,row in enumerate(rows):
        eligible=i>0 and short<times[i]-times[i-1]<=long
        weight=weights[i-1]if i else 0
        act,amount=increment(on,signals[i],eligible,row,weight)
        if act:
            if not on:out.update(switch=1,forfeit=row.read,last=int(i==len(rows)-1))
            out.update(writes=row.write,changed=1,convert=(weight if eligible and on else 0))
        out['difference20']+=amount
        on=act
    out.update(better=int(out['difference20']>0),worse=int(out['difference20']<0))
    valid(out['difference20']==39*(out['convert']-out['forfeit'])-15*out['writes'])
    return out

def extrema(rows,weights,signals,lag=None,short=SHORT,long=LONG):
    """Cost envelopes by current clock and state. Compute either sign by minimization."""
    valid(bool(rows) and len(signals)==len(rows))
    r=ranges([v.event for v in rows],lag,long)
    validate(r,weights,short,long)
    valid(all(w<=b.write for b,w in zip(rows[1:],weights,strict=True)))
    on,first=increment(False,signals[0],False,rows[0],0)
    def run(sign):
        dp={on:[(*r[0],first*sign)]}
        for i in range(1,len(rows)):
            lo,hi=r[i]
            dest={True:[],False:[]}
            for state,spans in dp.items():
                # Previous starts are ordered before every current start.
                # A time-independent transition can use the best predecessor.
                gain=weights[i-1]
                if hi-spans[0][0]<=short or lo-spans[-1][1]>long or (
                  (state and gain==0)or(not state and not (signals[i].trigger and signals[i].timed))):
                    ns,delta=increment(state,signals[i],False,rows[i],gain)
                    dest[ns].append((lo,hi,min(v for a,b,v in spans)+sign*delta))
                    continue
                for a,b,cost in spans:
                    for lower,upper,flag in bands(short,long,hi-a):
                        if lower>upper:continue
                        x=max(lo,a+lower);y=min(hi,b+upper)
                        if x>y:continue
                        ns,delta=increment(state,signals[i],flag,rows[i],gain)
                        dest[ns].append((x,y,cost+sign*delta))
            dp={k:envelope(v)for k,v in dest.items()if v}
        return sign*min(v for seq in dp.values()for a,b,v in seq)
    return run(1),run(-1)
def fixed_check(rows,weights,signals,lag=None,short=SHORT,long=LONG):
    valid(not any(s.timed for s in signals))
    first=next((i for i,s in enumerate(signals) if s.trigger),None)
    if first is None:return 0,0
    skip=[w if j>=first else 0 for j,w in enumerate(weights)]
    result=bounds([v.event for v in rows],skip,lag,short,long)
    penalty=39*rows[first].read+15*sum(v.write for v in rows[first:])
    return 39*result['lo']-penalty,39*result['hi']-penalty
