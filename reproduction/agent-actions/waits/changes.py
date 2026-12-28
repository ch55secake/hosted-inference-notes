"""Cost of a deletion in a fixed stream. Closed scenarios with no text or provider.

One JSON array per decision has seven fields, the first four as in phases.py,
then the generated units, visible units and their proposed nonnegative cut.
A null call list keeps the decision in the denominator with no timing credit.
"""
from pathlib import Path
from math import fsum,ceil
from fractions import Fraction as Q
from dataclasses import dataclass
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from budget import need,whole

@dataclass(frozen=True,slots=True)
class Edit:
    duration:int
    first:int
    stream:int
    calls:tuple|None
    generated:int
    visible:int
    units:int
    def __post_init__(self):
        need(all(whole(v)for v in (self.duration,self.first,self.stream,self.generated,self.visible,self.units)))
        need(self.first<=self.stream<=self.duration and self.units<=self.visible<=self.generated)
        if self.calls is not None:
            need(type(self.calls)is tuple)
            for row in self.calls:
                need(type(row)is tuple and len(row)==2 and all(whole(y)for y in row))
                b,c=row
                need(b<=min(c,self.stream) and c<=self.duration)
    def effect(self,p,q,batch=False):
        """Signed rational fraction p/q removed from the post-first clock."""
        need(type(p)is int and type(q)is int and q>0 and p<=q)
        if self.calls is None:return 0,1
        t=self.stream*q-(self.stream-self.first)*p
        old=self.stream
        new=t
        for b,c in self.calls:
            if c>old:old=c
            launch=t if batch else b*q-max(b-self.first,0)*p
            new=max(new,launch+(c-b)*q)
        return old*q-new,q
    def fraction(self,param,price):
        if price=='us':
            den=(self.stream-self.first)*1000
        elif price=='all':den=1000000*self.generated
        else:need(price=='visible');den=1000000*self.visible
        if den==0:return 0,1
        return min(param*self.units,den),den

def parse(data):
    need(type(data)is list and len(data)==7)
    calls=data[3]
    if calls is not None:
        need(type(calls)is list and len(calls)<=4096 and all(type(row)is list for row in calls))
        calls=tuple(map(tuple,calls))
    return Edit(*data[:3],calls,*data[4:])

def solve(rows,total,price,batch=False):
    """Smallest integer ppm multiplier or microsecond price, exact at both neighbors."""
    def results(x):
        for r in rows:yield r.effect(*r.fraction(x,price),batch)
    def reaches(x):
        return 10*fsum(a/b for a,b in results(x))>=total
    def exact(x):
        return 10*sum(Q(a,b)for a,b in results(x))>=total
    def threshold(x):
        if x is None:return dict(minimum=None,saturated=0,saturated_units=0)
        capped=[r for r in rows if r.units and r.fraction(x,price)[0]==r.fraction(x,price)[1]]
        return dict(minimum=x,saturated=len(capped),saturated_units=sum(a.units for a in capped))
    lo=0;hi=1
    cap=max(((r.stream-r.first)*1000 if price=='us'else r.generated*1000000 for r in rows),default=1)
    while hi<cap and not reaches(hi):lo=hi;hi*=2
    if not reaches(hi) and not exact(hi):return threshold(None)
    while hi-lo>1:
        middle=(lo+hi)//2
        if reaches(middle):hi=middle
        else:lo=middle
    if not exact(hi) or exact(hi-1):
        lo=0;hi=max(1,cap)
        if not exact(hi):return threshold(None)
        while hi-lo>1:
            middle=(lo+hi)//2
            if exact(middle):hi=middle
            else:lo=middle
    need(exact(hi) and not exact(hi-1))
    return threshold(hi)

def summarize(rows):
    duration=sum(r.duration for r in rows)
    need(duration>0)
    chosen=[r for r in rows if r.calls is not None and r.units>0 and r.stream>r.first]
    def value(x,k,b):
        return round(fsum(a/c for r in chosen for a,c in (r.effect(*r.fraction(x,k),b),)),6)
    data={}
    for k in ['all','visible','us']:
        marks=(10000,20000,30000,40000,50000,60000,80000,100000)if k=='us'else(
           250000,500000,750000,1000000,1500000,2000000,2500000,3000000,4000000)
        for batch in (False,True):
            scenario=solve(chosen,duration,k,batch)
            scenario['gain_ms']={str(x):value(x,k,batch)for x in marks}
            data[k+('_batch'if batch else '')]=scenario
    return dict(decisions=len(rows),duration_ms=duration,generated=sum(x.generated for x in rows),
        after_ms=sum(x.stream-x.first for x in rows),units=sum(x.units for x in rows),
        changed=len(chosen),changed_units=sum(x.units for x in chosen),
        unchanged_clock=sum(x.units>0 and x.stream==x.first for x in rows),
        scenarios=data)

def analyze(src):
    rows=[]
    while True:
        raw=src.readline(1<<20)
        if not raw:break
        need(len(raw)<1<<20)
        rows.append(parse(json.loads(raw)))
    return summarize(rows)
if __name__=='__main__':
    try:
        need(__debug__ and len(sys.argv)==1)
        print(json.dumps(analyze(sys.stdin.buffer),sort_keys=True,indent=2))
    except Exception:
        sys.stderr.write('Unsupported change record. See waits/README.md for the numerical format.\n')
        raise SystemExit(2)
