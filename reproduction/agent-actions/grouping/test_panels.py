"""Use an independent brute rational threshold and hand-counted adjacent pair."""
from fractions import Fraction
from pathlib import Path
import json,random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from panels import Decision,Point,score
from port import adjusted
from scale import fit,tally,optimum,predict

def rank(rows,t,s):
    hit=false=positive=0
    for y,x,z in rows:
        label=y+x*s>=t;outcome=z>=t
        hit+=label and outcome;false+=label and not outcome;positive+=outcome
    return Fraction(2*hit,max(1,hit+false+positive)),-false,-s

def suite():
    rng=random.Random(300)
    for _ in range(800):
        rows=[tuple(rng.randrange(23)for _ in range(3))for _ in range(rng.randrange(18))]
        t=rng.randrange(1,20)
        pivots={Fraction(t-y,x) for y,x,z in rows if x and y<t}|{Fraction(0)}
        brute=max(pivots,key=lambda v:rank(rows,t,v))
        assert optimum(rows,t)==brute
        for y,x,z in rows:assert (predict(brute,y,x)>=t)==(y+x*brute>=t)
    q=Point(Decision(1200,801,212,2,1,600,100),Decision(1531,1197,15,0,0,0,0))
    assert q.eligible and q.outcome==334 and q.growth==331
    assert q.guesses()['standard']==334
    assert adjusted('astra_63',q)==337 and adjusted('opus_56',q)==396
    r=score(q)
    assert r['standard']['exact']==r['growth_standard']['exact']==1
    assert r['support']['gap']==3 and r['standard']['4096_tn']==1
    for a in [Decision(0,0,1,2,1,2,2),Decision(100,0,1,0,0,0,0),
            Decision(100,0,1,1,0,2,2,False)]:
        assert not Point(a,q.after).eligible
    return dict(exhaustive=800,synthetic_pair=True)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
