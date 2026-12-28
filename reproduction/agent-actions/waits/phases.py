"""Clock projections for a stream and parallel actions. No text or commands required.

Input lines are [duration, first, stream, [[dispatch, finish], ...]]. The times
are integer milliseconds after creation. Output contains only pooled numbers.
"""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as Q
from math import ceil
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from budget import need,whole

MODES=('first','after','stream','service')
PPM=10**6
RATES=(1,5,10,15,20,25,30,40,50,75,100)

@dataclass(frozen=True,slots=True)
class Timed:
    duration:int
    first:int
    stream:int
    calls:tuple
    def __post_init__(self):
        need(all(whole(u) for u in [self.duration,self.first,self.stream]))
        need(self.first<=self.stream<=self.duration)
        need(type(self.calls)is tuple and all(
            type(pair)is tuple and len(pair)==2 and all(whole(x)for x in pair)
            and pair[0]<=min(self.stream,pair[1]) and pair[1]<=self.duration
            for pair in self.calls))
    @property
    def peak(self):
        return max([self.stream,*[c for _,c in self.calls]])
    @property
    def after(self):
        return self.stream-self.first
    def lines(self,mode):
        """Each affine piece is (gap to old last event, shrinkable duration)."""
        need(mode in MODES)
        peak=self.peak
        paths=(*self.calls,(self.stream,self.stream))
        if mode=='service':return tuple((peak-c,c-b)for b,c in paths)
        if mode=='after':return tuple((peak-c,max(0,b-self.first))for b,c in paths)
        if mode=='first':return tuple((peak-c,min(b,self.first))for b,c in paths)
        return tuple((peak-c,b)for b,c in paths)
    def cut(self,change,style='scaled'):
        """Move launches as time is removed after first token. Signed changes allowed."""
        need(isinstance(change,(int,Q)) and change<=self.after)
        need(style in ('scaled','batch','early','late'))
        def shift(u):
            y=max(0,u-self.first)
            if style=='batch':return u-self.stream+change
            if u==self.stream:return change
            if not y:return 0
            if style=='scaled':return Q(y,self.after)*change
            if style=='early':return min(change,y)
            return max(0,change-(self.stream-u))
        peak=self.peak
        return min([peak-self.stream+change,*[peak-c+shift(b) for b,c in self.calls]])

def parse(row):
    need(type(row)is list and len(row)==4 and type(row[3])is list and len(row[3])<=4096)
    need(all(type(x)is list for x in row[3]))
    return Timed(*row[:3],tuple(map(tuple,row[3])))

def segments(lines):
    """Lower envelope of affine gains on [0,1]. Store a slope at each entrance."""
    stack=[]
    for h,m in sorted(lines,key=lambda x:(-x[1],x[0])):
        if stack and stack[-1][1]==m:continue
        while stack:
            gap,slope,start=stack[-1]
            at=Q(h-gap,slope-m)
            if at>start:break
            stack.pop()
        if not stack:at=Q(0)
        if at<1:stack.append((h,m,at))
    need(stack and stack[0][0]==0)
    return stack

def project(rows,mode,total=None):
    """Exact target inversion plus independent ppm bisection and selected projections."""
    if total is None:total=sum(q.duration for q in rows)
    need(type(total)is int and total>=sum(q.duration for q in rows) and total>0)
    laws=[q.lines(mode)for q in rows]
    events=Counter()
    for lines in laws:
        prior=0
        for _,slope,rate in segments(lines):
            events[rate]+=slope-prior
            prior=slope
    goal=Q(total,10)
    slope=0;left=Q(0);amount=Q(0);target=None
    intervals=[]
    for at,delta in sorted(events.items())+[(Q(1),0)]:
        end=amount+(at-left)*slope
        if at>left:intervals.append((left,amount,slope,at))
        if target is None and end>=goal:
            target=left+(goal-amount)/slope
        amount=end;left=at;slope+=delta
        need(slope>=0)
    def direct(x):
        return sum(min(g*PPM+m*x for g,m in lines)for lines in laws)
    need(direct(0)==0 and direct(PPM)==amount*PPM)
    ppm=None
    if direct(PPM)*10>=total*PPM:
        lo=0;hi=PPM
        while hi-lo>1:
            mid=(lo+hi)//2
            if 10*direct(mid)>=total*PPM:hi=mid
            else:lo=mid
        ppm=hi
    need(ppm==(None if target is None else ceil(target*PPM)))
    samples={}
    for pct in RATES:
        r=Q(pct,100)
        a,b,m,_=next(seg for seg in intervals if seg[0]<=r<=seg[-1])
        ms=b+(r-a)*m
        need(ms*PPM==direct(pct*10000))
        samples[str(pct)]=round(float(ms),6)
    return dict(breaks=len(intervals)-1,maximum_ms=int(amount),initial_slope_ms=events[0],
                target_ppm=ppm,target_fraction=round(float(target),10)if target is not None else None,
                maximum_fraction=round(float(amount/total),8),gain_ms=samples)

def analyze(src):
    rows=[]
    while True:
        raw=src.readline(1<<20)
        if not raw:break
        need(len(raw)<1<<20)
        rows.append(parse(json.loads(raw)))
    return dict(decisions=len(rows),duration_ms=sum(r.duration for r in rows),
                scenarios={k:project(rows,k)for k in MODES})
if __name__=='__main__':
    try:
        need(__debug__ and len(sys.argv)==1)
        print(json.dumps(analyze(sys.stdin.buffer),indent=2,sort_keys=True))
    except Exception:
        sys.stderr.write('Unsupported phase record. See waits/README.md for the numerical format.\n')
        raise SystemExit(2)
