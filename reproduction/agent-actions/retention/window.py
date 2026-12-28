"""Exact extrema over ordered integer time intervals for consecutive starts.
An edge earns its integer weight if short < difference <= long.
There is no probability distribution and no simulation of an actual service.
"""
from __future__ import annotations
from heapq import heappop,heappush
from dataclasses import dataclass

MINUTE=60_000
SHORT=5*MINUTE
LONG=60*MINUTE
def valid(condition):
    if not condition:raise ValueError('unsupported clock')
def whole(x):return type(x)is int
def ranges(events,lag=None,upper=LONG):
    a=tuple(events)
    valid(whole(upper)and upper>0 and (lag is None or whole(lag)and lag>=0))
    valid(all(whole(t) for t in a)and all(k<=m for k,m in zip(a,a[1:])))
    out=[]
    for i,t in enumerate(a):
        start=a[i-1] if i else t-upper-1
        if lag is not None:start=max(start,t-lag)
        out.append((start,t))
    return tuple(out)
def validate(windows,weights,short,long):
    valid(whole(short)and whole(long) and 0<=short<long)
    valid(len(weights)==max(0,len(windows)-1) and all(whole(v)and v>=0 for v in weights))
    last=None
    for a,b in windows:
        valid(whole(a) and whole(b) and a<=b and (last is None or last<=a));last=b
def independent(windows,weights,short=SHORT,long=LONG):
    validate(windows,weights,short,long)
    least=most=0
    for (a,b),(c,d),w in zip(windows[:-1],windows[1:],weights,strict=True):
        lower,upper=c-b,d-a
        most+=w*(upper>short and lower<=long)
        least+=w*(lower>short and upper<=long)
    return least,most
def value(times,weights,short=SHORT,long=LONG):
    return sum(w for a,b,w in zip(times[:-1],times[1:],weights,strict=True)if short<b-a<=long)
def envelope(slabs):
    # Half-open coordinates in events, closed integer slabs in the returned list.
    # All scores here are minimized. Ties need not retain a unique predecessor.
    order=sorted(slabs)
    heap=[];n=len(order);j=0;out=[]
    x=order[0][0]
    while True:
        while j<n and order[j][0]<=x:
            _,stop,cost=order[j];j+=1
            heappush(heap,(cost,stop))
        while heap and heap[0][1]<x:heappop(heap)
        if not heap:
            if j==n:return out
            x=order[j][0];continue
        best,right=heap[0]
        if j<n:right=min(right,order[j][0]-1)
        if out and out[-1][2]==best and out[-1][1]==x-1:out[-1]=(out[-1][0],right,best)
        else:out.append((x,right,best))
        x=right+1
def bands(short,long,width):
    return ((0,short,0),(short+1,long,1),(long+1,width,0))
def advance(previous,lo,hi,w,short,long):
    if not w or hi-previous[0][0]<=short or lo-previous[-1][1]>long:
        return [(lo,hi,min(v for _,_,v in previous))]
    spans=[]
    for a,b,cost in previous:
        for low,high,flag in bands(short,long,hi-a):
            if low>high:continue
            left=max(lo,a+low);right=min(hi,b+high)
            if left<=right:spans.append((left,right,cost+w*flag))
    result=envelope(spans)
    valid(result[0][0]==lo and result[-1][1]==hi and
          all(x[1]+1==y[0]for x,y in zip(result,result[1:])))
    return result

@dataclass(frozen=True,slots=True)
class Witness:
    total:int
    times:tuple[int,...]
    pieces:int

def solve(windows,weights,short=SHORT,long=LONG,maximize=False):
    """Return an extremal sum and one start time per observation attaining it."""
    validate(windows,weights,short,long)
    if not windows:return Witness(0,(),0)
    sign=-1 if maximize else 1
    stack=[[(windows[0][0],windows[0][1],0)]]
    for (a,b),w in zip(windows[1:],weights,strict=True):
        stack.append(advance(stack[-1],a,b,w*sign,short,long))
    best,t=min((v,b)for a,b,v in stack[-1])
    target=best;witness=[t]
    for i in reversed(range(len(weights))):
        previous=stack[i]
        back=None
        for a,b,v in previous:
            for low,high,flag in bands(short,long,t-a):
                left=max(a,t-high);right=min(b,t-low)
                if left<=right and v+weights[i]*sign*flag==target:
                    back=(right,v);break
            if back is not None:break
        valid(back is not None)
        t,target=back;witness.append(t)
    starts=tuple(reversed(witness))
    valid(all(a<=t<=b for t,(a,b) in zip(starts,windows,strict=True)))
    valid(value(starts,weights,short,long)==sign*best)
    return Witness(sign*best,starts,max(map(len,stack)))

def bounds(events,weights,lag=None,short=SHORT,long=LONG):
    r=ranges(events,lag,long)
    a,b=independent(r,weights,short,long)
    x=solve(r,weights,short,long);y=solve(r,weights,short,long,True)
    point=value(events,weights,short,long)
    valid(a<=x.total<=point<=y.total<=b)
    return dict(lo=x.total,hi=y.total,point=point,separate_lo=a,separate_hi=b)
def units(ordinary,reads,writes,output):
    """Base-input-price twentieths under the tariff declared in the study."""
    valid(all(whole(t) and t>=0 for t in (ordinary,reads,writes,output)))
    return 20*ordinary+reads+25*writes+100*output
def saving(writes,converted):
    valid(whole(converted)and whole(writes)and 0<=converted<=writes)
    return 39*converted-15*writes
