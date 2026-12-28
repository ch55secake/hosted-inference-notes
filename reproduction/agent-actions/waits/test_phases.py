"""Verify envelope inversion and dispatch rules by separate schedule calculations."""
from fractions import Fraction as F
from itertools import combinations,product
from pathlib import Path
from io import BytesIO
import json,random,sys,math
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from phases import Timed,MODES,parse,segments,project,analyze

def reference(q,mode,rate):
    def at(x):
        f=min(q.first,x)
        after=x-f
        return ((1-rate if mode in ('stream','first')else 1)*f+
                (1-rate if mode in ('stream','after')else 1)*after)
    old=max([q.stream,*[c for b,c in q.calls]])
    scale=1-rate if mode=='service'else 1
    new=max([at(q.stream),*[at(b)+scale*(c-b)for b,c in q.calls]])
    return old-new

def enumerate_cuts(q,amount):
    # Enumerate every integer choice of removed unit intervals. The first and
    # last choices realize the maximum and minimum shifts of each launch.
    savings=[]
    before=max([q.stream,*[c for b,c in q.calls]])
    for chosen in combinations(range(q.first+1,q.stream+1),amount):
        new=max([q.stream-amount,*[c-sum(i<=b for i in chosen)for b,c in q.calls]])
        savings.append(before-new)
    return min(savings),max(savings)

def validate(q,rate):
    for mode in MODES:
        claim=min(gap+rate*m for gap,m in q.lines(mode))
        v=reference(q,mode,rate)
        assert v==claim
        law=segments(q.lines(mode))
        h,m,_=next(a for a in reversed(law)if a[2]<=rate)
        assert h+rate*m==v
        if mode=='after':
            amount=rate*q.after
            assert q.cut(amount)==v and q.cut(amount,'early')>=v>=q.cut(amount,'late')>=q.cut(amount,'batch')
            wait=max([0,*[c-b for b,c in q.calls]])
            assert q.cut(amount,'batch')==q.peak-(q.stream-amount+wait)
    for d in (-1,F(-5,2),0):
        if not q.after:continue
        r=F(d,q.after)
        t=q.cut(d)
        assert t==reference(q,'after',r)
        assert q.cut(d,'early')<=t<=q.cut(d,'late')
        assert q.cut(d,'batch')<=t

def suite():
    tiny=deletions=0
    for s in range(4):
        terms=[(b,c)for b in range(s+1)for c in range(b,5)]
        for n in range(3):
            for calls in product(terms,repeat=n):
                for f in range(s+1):
                    a=Timed(4,f,s,calls)
                    validate(a,F(2,5))
                    for k in range(a.after+1):
                        assert enumerate_cuts(a,k)==(a.cut(k,'late'),a.cut(k,'early'))
                        deletions+=1
                    tiny+=1
    rng=random.Random(798022)
    def make():
        e=rng.randrange(1,2001);s=rng.randrange(e+1);f=rng.randrange(s+1)
        pairs=[]
        for i in range(rng.randrange(9)):
            b=rng.randrange(s+1)
            pairs.append((b,rng.randrange(b,e+1)))
        return Timed(e,f,s,tuple(pairs))
    for _ in range(3000):validate(make(),F(rng.randrange(101),100))
    for _ in range(150):
        cases=[make()for _ in range(rng.randrange(1,8))]
        total=sum(v.duration for v in cases)+rng.randrange(500)
        for mode in MODES:
            row=project(cases,mode,total)
            def reached(x):
                return 10*sum(reference(q,mode,F(x,1000000))for q in cases)>=total
            p=row['target_ppm']
            if p is None:assert not reached(1000000)
            else:assert 0<p<=1000000 and reached(p) and not reached(p-1)
    invalid=[[1,2,3,[]],[True,0,0,[]],[1,0,0,[[1,1]]],[2,1,2,[[2,1]]],[1,1,1,[[1,2]]],
             [1,0,1,[[0,1.0]]],[1,0,1,[[-1,0]]],[1,0,1,[[0,1,2]]],None,{},[0,0,0,[]]*2]
    for data in invalid:
        try:parse(data)
        except ValueError:pass
        else:raise AssertionError('invalid input admitted')
    v=analyze(BytesIO((D/'phase-example.jsonl').read_bytes()))
    assert v['duration_ms']==20000 and v['decisions']==3
    assert [v['scenarios'][k]['target_ppm']for k in MODES]==[None,769231,588236,125787]
    assert project([],'service',100)['maximum_ms']==0
    return dict(schedules=tiny,removals=deletions,random=3000,inversions=600,invalid_schedules=len(invalid))
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
