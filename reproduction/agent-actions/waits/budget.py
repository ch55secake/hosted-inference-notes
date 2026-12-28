"""Bound the clock effect of earlier notifications on overlapping calls.

Each line is [duration, stream_end, [[dispatch, finish, max_advance], ...]].
Times are nonnegative integer milliseconds, relative to decision creation.
The default comparison target is 10% of summed decision duration.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from timers import uniform,removable

def need(x):
    if not x:raise ValueError('unsupported numerical input')
def whole(v):return type(v)is int and 0<=v<=2**53-1

def bounds(stream,finish,delays):
    """Sharp lower, independent and sharp upper expectations with uniform advances."""
    g=removable(stream,finish,delays)
    if not g:return F(0),F(0),F(0)
    top=max(finish)
    lines=[(top-c,d) for c,d in zip(finish,delays) if top-c<g]
    need(all(d>0 and gap+d>=g for gap,d in lines))
    if len(lines)==1:
        q=F(g)-F(g*g,2*lines[0][1])
        return q,q,q
    # Integrate the positive part of one minus the sum of the linear CDF pieces.
    lower=F(0);slope=F(0);intercept=F(1);last=F(0)
    for gap,d in sorted(lines)+[(g,1)]:
        end=min(F(gap),intercept/slope if slope else F(g))
        lower+=(end-last)*(2*intercept-slope*(last+end))/2
        if end<gap or slope*end>=intercept:break
        last=end;slope+=F(1,d);intercept+=F(gap,d)
    # Integrate one minus the maximum CDF. A line can enter this maximum
    # only if its slope is larger than the previous slope.
    stack=[(F(0),F(0),F(0))]
    for gap,d in sorted(lines,key=lambda p:(-p[1],p[0])):
        m=F(1,d);b=-F(gap,d)
        if stack[-1][0]==m:continue
        while True:
            prev,offset,start=stack[-1]
            cross=(offset-b)/(m-prev)
            if len(stack)==1 or cross>start:break
            stack.pop()
        stack.append((m,b,cross))
    upper=F(g)
    for i,(m,b,a) in enumerate(stack):
        if a>=g:break
        z=min(F(g),stack[i+1][2]if i+1<len(stack)else F(g))
        upper-=(z-a)*(m*(z+a)+2*b)/2
    independent=uniform(stream,finish,delays)
    need(0<=lower<=independent<=upper<=g)
    return lower,independent,upper

def invert(hist,goal):
    """Smallest common cap giving at least goal, or None when the goal is too large."""
    need(isinstance(goal,(int,F))and goal>=0)
    need(all(whole(v)and whole(n)for v,n in hist.items()))
    if goal==0:return F(0)
    remaining=sum(hist.values());fixed=0
    for cap,n in sorted(hist.items()):
        if fixed+cap*remaining>=goal:return (F(goal)-fixed)/remaining
        fixed+=cap*n;remaining-=n
    return None

def stats(data):
    need(type(data)is list and len(data)==3)
    duration,stream,calls=data
    need(whole(duration)and whole(stream)and stream<=duration)
    need(type(calls)is list and len(calls)<=128)
    finishes=[];delays=[]
    for row in calls:
        need(type(row)is list and len(row)==3 and all(whole(v)for v in row))
        b,c,d=row
        need(b<=stream and b<=c<=duration and d<=c-b)
        finishes.append(c);delays.append(d)
    amount=removable(stream,finishes,delays)
    lower,independent,upper=bounds(stream,finishes,delays)
    return Counter(decisions=1,duration_ms=duration,calls=len(calls),active=sum(v>0 for v in delays),
                    positive=int(amount>0),gain_ms=amount,lower=lower,independent=independent,upper=upper)
def analyze(src):
    out=Counter();hist=Counter()
    while True:
        raw=src.readline(1<<20)
        if not raw:break
        need(len(raw)<1<<20)
        c=stats(json.loads(raw))
        out.update(c);hist[c['gain_ms']]+=1
    need(out['duration_ms']>0)
    cap=invert(hist,F(out['duration_ms'],10))
    v={k:(round(float(x),6) if type(x)is F else x)for k,x in out.items()}
    v['threshold_ms']=float(cap)if cap is not None else None
    v['maximum_fraction']=round(out['gain_ms']/out['duration_ms'],8)
    return v
if __name__=='__main__':
    try:
        need(__debug__ and len(sys.argv)==1)
        print(json.dumps(analyze(sys.stdin.buffer),sort_keys=True))
    except Exception:
        sys.stderr.write('Unsupported clock record. See waits/README.md for the numerical format.\n')
        raise SystemExit(2)
