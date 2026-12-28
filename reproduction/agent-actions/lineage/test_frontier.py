"""Check the frontier algorithm against an independent bit-vector calculation."""
from pathlib import Path
import sys,json,random
from collections import Counter
from itertools import product
sys.path.insert(0, str(Path(__file__).resolve().parent))
from frontier import feasible
from bounds import targets
from pending import replay,tracked_pairs
from correspond import Refusal

def suite():
    totals=Counter()
    words=[w for n in range(4) for w in product('ab',repeat=n)]
    for x,y in product(words,repeat=2):
        for p in range(len(x)+1):
            for k in range(len(x)-p+1):
                for margin in (0,1):
                    s=targets(x,y,p,k,margin=margin)
                    for a in range(len(x)+2):
                        for b in range(len(y)+2):
                            for exact in (False,True):
                                v=feasible(x,y,p,k,a,b,margin=margin,exact=exact)
                                assert v==s.possible(a,b,exact=exact)
                                totals['small']+=1
    rng=random.Random(84426)
    for _ in range(2000):
        x=tuple(rng.randrange(6) for _ in range(rng.randrange(55)))
        y=tuple(rng.randrange(6) for _ in range(rng.randrange(55)))
        p=rng.randrange(len(x)+1);k=rng.randrange(len(x)-p+1)
        w=rng.randrange(5)
        if rng.random()<0.5:
            t=rng.randrange(len(y)+1)
            y=y[:t]+x[max(0,p-w):p+k+w]+y[t:]
        a,b=rng.randrange(len(x)+5),rng.randrange(len(y)+5)
        for exact in (False,True):
            v=feasible(x,y,p,k,a,b,margin=w,exact=exact)
            assert v==targets(x,y,p,k,margin=w).possible(a,b,exact=exact)
            totals['random']+=1
    for _,x,pieces,_ in replay():
        if len(pieces)<2:continue
        for j,(p,k,add) in enumerate(pieces):
            prior=pieces[:j]+pieces[j+1:]
            y,_=tracked_pairs(x,prior)
            a=sum(r for _,r,_ in prior)
            b=sum(len(r) for _,_,r in prior)
            for w in (0,1):
                expected=targets(x,y,p,k,margin=w).possible(a,b)
                try:actual=feasible(x,y,p,k,a,b,margin=w)
                except Refusal:totals['declined']+=1
                else:
                    assert actual==expected
                    totals['public']+=1
    return totals
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
