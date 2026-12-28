"""Direct rescheduling, no recorded data. Independent event-calendar calculation."""
from pathlib import Path
import sys,itertools,json,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
def trial(ticks,qs,checks):
    t,_,s,e=ticks
    receipt=bound(ticks,qs,checks)
    def finish(fn):
        x=s
        for j,p in enumerate(qs):x=max(x,fn(j,p)+p.c-p.b)
        return x
    ordinary=finish(lambda j,p:p.b)
    assert ordinary-s==receipt['tail_ms']
    assert ordinary-finish(lambda j,p:t)==receipt['all_at_start_ms']
    assert ordinary-finish(lambda j,p:min(q.b for q in qs))==receipt['first_ms']
    assert ordinary-finish(lambda j,p:min(q.a for q in qs))==receipt['input_first_ms']
    assert ordinary-finish(lambda j,p:t if j in checks else p.b)==receipt.get('check_ms',0)
    assert finish(lambda j,p:s)-ordinary==receipt['overlap_ms']
def main():
    cases=0
    for s in range(1,5):
        tick=(1,1,s+1,s+5)
        rows=[Tool('read',True,a,b,c)for a in range(1,s+2)for b in range(a,s+2)for c in range(b,s+6)]
        for batch in itertools.product(rows,repeat=2):
            for checks in [[],[0],[1],[0,1]]:
                trial(tick,batch,checks);cases+=1
    rng=random.Random(621811)
    for _ in range(10000):
        p=rng.randint(1,30)
        rows=[]
        for j in range(p):
            a,b=sorted([rng.randint(1,12000)for _ in range(2)])
            rows.append(Tool('shell',True,a,b,rng.randint(b,100000)))
        trial((1,1,12000,100000),rows,[j for j in range(p)if rng.randrange(2)])
    print('replay math:',cases,'tiny and 10000 randomized')
if __name__=='__main__':main()
