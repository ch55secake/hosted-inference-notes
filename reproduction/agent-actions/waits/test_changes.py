"""Independent checks of rational per-decision time charges and thresholds."""
from fractions import Fraction as F
from pathlib import Path
import sys,json,random
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from changes import Edit,summarize,parse,solve
from phases import Timed

def suite():
    data=[parse(json.loads(t)) for t in (D/'change-example.jsonl').read_text().splitlines()]
    observed=summarize(data)
    for key,want in [('all',4444445),('visible',3076924),('us',20589),
                     ('all_batch',5454546),('visible_batch',3711341),('us_batch',27693)]:
        assert observed['scenarios'][key]['minimum']==want
    bad=[[3,1,2,[],0,0,1],[1,0,0,[],2,3,0],[1,0,1,[],10,2,-1],
         [1,0,1,[],10,2,True],[1,0,1,[[1,0]],1,1,1],[1,0,1,None,1,1,1,1]]
    for d in bad:
        try:parse(d)
        except ValueError:pass
        else:raise AssertionError('invalid change admitted')
    rng=random.Random(53578)
    def make():
        d=rng.randrange(2,900);s=rng.randrange(1,d+1);f=rng.randrange(s)
        pairs=[]
        for _ in range(rng.randrange(5)):
            b=rng.randrange(s+1)
            pairs.append((b,rng.randrange(b,d+1)))
        g=rng.randrange(1,1000);v=rng.randrange(1,g+1)
        return Edit(d,f,s,tuple(pairs),g,v,rng.randrange(1,v+1))
    def clock(r):return Timed(r.duration,r.first,r.stream,r.calls)
    for i in range(1600):
        row=make();q=clock(row)
        p=rng.randrange(-row.generated,row.generated+1)
        for batch in (False,True):
            y=F(*row.effect(p,row.generated,batch))
            assert y==q.cut(F(q.after*p,row.generated),'batch'if batch else'scaled')
    scenarios=0
    for _ in range(80):
        rows=[make() for i in range(1+rng.randrange(5))]
        length=sum(r.duration for r in rows)+rng.randrange(1000)
        for price in ('all','visible','us'):
            for batch in (False,True):
                x=solve(rows,length,price,batch)['minimum']
                def hits(a):
                    gain=F(0)
                    for r in rows:
                        q=clock(r)
                        if price=='us':change=F(a*r.units,1000)
                        else:
                            base=r.generated if price=='all' else r.visible
                            change=F(q.after*a*r.units,10**6*base)
                        gain+=q.cut(min(q.after,change),'batch'if batch else 'scaled')
                    return gain*10>=length
                if x is None:assert not hits(10**12)
                else:assert hits(x) and not hits(x-1)
                scenarios+=1
    x=summarize([Edit(100,0,90,None,100,50,50)])
    assert not x['changed'] and all(d['minimum']is None for d in x['scenarios'].values())
    # An exact one-tenth equality at a scale where floats can round to an adjacent threshold.
    for k in [3000,2**52+7]:
        assert solve([Edit(k,0,k,(),k,k,1)],k,'all')['minimum']==100000*k
    return dict(invalid_changes=len(bad),signed_effects=3200,scenarios=scenarios,equalities=2)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
