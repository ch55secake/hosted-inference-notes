"""Enumerate all preserved ranges and all edit counts on small sequences."""
import sys,json,random
from itertools import combinations,product
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bounds import targets,prefix_lengths,Refusal
from test_align import table

def brute(x,y,p,k):
    n=len(x);m=len(y)
    out=set()
    for t in range(m-k+1):
        if x[p:p+k]!=y[t:t+k]:continue
        def lengths(left,right):
            return {a for a in range(min(len(left),len(right))+1)
                    for u in combinations(left,a)for v in combinations(right,a)if u==v}
        for a in lengths(x[:p],y[:t]):
            for b in lengths(x[p+k:],y[t+k:]):
                out.add((t,n-k-a-b,m-k-a-b))
    return out

def suite():
    stats=Counter()
    words=[seq for n in range(5)for seq in product((0,1),repeat=n)]
    for x,y in product(words,repeat=2):
        n=len(x);m=len(y)
        assert prefix_lengths(x,y)==table(x,y)[-1]
        for p in range(n+1):
            for k in range(n-p+1):
                ref=brute(x,y,p,k)
                spec=targets(x,y,p,k)
                for d in range(n+2):
                    for i in range(m+2):
                        for flag in [False,True]:
                            expected={j for j,a,b in ref if ((a==d and b==i)if flag else (a<=d and b<=i))}
                            assert set(spec.possible(d,i,exact=flag))==expected
                            stats['lookups']+=1
                stats['bodies']+=1
    rng=random.Random(51212)
    for _ in range(1800):
        rad=rng.randrange(1,8)
        x=tuple(rng.randrange(rad)for i in range(rng.randrange(70)))
        y=tuple(rng.randrange(rad)for i in range(rng.randrange(70)))
        p=rng.randrange(len(x)+1);k=rng.randrange(len(x)-p+1);w=rng.randrange(5)
        a=max(0,p-w);b=min(len(x),p+k+w)
        if rng.random()<0.5:
            t=rng.randrange(len(y)+1);y=y[:t]+x[a:b]+y[t:]
        f=table(x[:a],y)[-1]
        r=table(x[b:][::-1],y[::-1])[-1]
        expected=[]
        for t in range(len(y)-b+a+1):
            if x[a:b]!=y[t:t+b-a]:continue
            l=f[t]+b-a+r[len(y)-t-b+a]
            expected.append((t+p-a,len(x)-l,len(y)-l))
        assert tuple(expected)==targets(x,y,p,k,margin=w).costs
        stats['random']+=1
    # Disjointness violated. The only surviving row is an unrelated duplicate.
    assert targets(('a','a'),('a',),0,1).possible(1,0)==(0,)
    # The exact totals cannot consume a protected row.
    assert targets('aa','aa',0,2).possible(1,1,exact=True)==()
    assert targets('aaa','aaaa',1,1,margin=1).possible(0,1)==(1,2)
    for args in [('ab','a',-1,0),('ab','a',2,1),('a','a',True,0),('x'*20001,'y',0,1)]:
        try:targets(*args)
        except Refusal:stats['refused']+=1
        else:raise AssertionError()
    return stats
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
