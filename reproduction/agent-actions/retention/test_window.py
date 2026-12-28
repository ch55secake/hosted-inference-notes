"""Independent exhaustive oracle for discrete time ranges and both extrema."""
from itertools import product
from pathlib import Path
from random import Random
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from window import solve,bounds,ranges,independent,units,saving

def oracle(r,w,a,b):
    outcomes=[]
    for schedule in product(*(range(x,y+1)for x,y in r)):
        n=0
        for j,weight in enumerate(w):
            gap=schedule[j+1]-schedule[j]
            if a<gap and gap<=b:n+=weight
        outcomes.append(n)
    return min(outcomes),max(outcomes)
def test(r,w,a,b):
    lo,hi=oracle(r,w,a,b)
    assert solve(r,w,a,b).total==lo
    assert solve(r,w,a,b,True).total==hi
    p,q=independent(r,w,a,b)
    assert p<=lo<=hi<=q
    return (lo>p)+(hi<q)
def suite():
    n=gap=0
    for size in range(5):
        for increments in product(range(4),repeat=size):
            t=0;points=[]
            for v in increments:t+=v;points.append(t)
            for w in product((0,1,3),repeat=max(size-1,0)):
                for a,b in [(0,2),(1,3),(2,4)]:
                    gap+=test(ranges(points,3,b),w,a,b);n+=1
    rng=Random(4612026)
    for _ in range(4000):
        r=[];t=0
        for _ in range(rng.randint(1,7)):
            left=t+rng.randrange(9)
            t=left+rng.randrange(5)
            r.append((left,t))
        w=[rng.randrange(101)for _ in r[1:]]
        a=rng.randrange(8);b=a+rng.randint(1,12)
        gap+=test(r,w,a,b);n+=1
    # No choice at individual endpoints can make both gaps eligible together.
    x=bounds([0,2,4],[3,4],lag=2,short=3,long=4)
    assert x['separate_hi']==7 and x['hi']==4
    # At least one individually optional edge can be jointly unavoidable.
    y=bounds([0,4,8,12],[1,1,1],lag=4,short=2,long=100)
    assert y['separate_lo']==0 and y['lo']>0
    for r,w in [([(0,1),(0,2)],[1]),([(2,1),(2,3)],[1]),([(0,1)],[1]),
                  ([(0,0),(1,1)],[-4]),([(1,2),(2,3)],[True])]:
        try:solve(r,w,1,2)
        except ValueError:continue
        raise AssertionError('invalid accepted')
    assert units(1,2,3,4)==497 and saving(13,5)==0 and saving(13,6)==39
    return dict(exhaustive=n-4000,random=4000,different_endpoints=gap)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
