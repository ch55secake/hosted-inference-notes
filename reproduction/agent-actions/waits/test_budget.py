"""Independent enumeration and integration on small fabricated batches."""
from fractions import Fraction as F
from collections import Counter
from itertools import product,combinations
from pathlib import Path
import io,json,sys,random
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from budget import stats,analyze,invert,bounds
from timers import removable,leading
from scope import screen

def caps(s,c,d):
    top=max([s,*c])
    return top-max([s,*[x-y for x,y in zip(c,d)]])

def interpolate(xs,ys):
    # Lagrange interpolant integrated from 0 to 1.
    answer=F(0)
    for i,x in enumerate(xs):
        p=[F(1)]
        for j,z in enumerate(xs):
            if i==j:continue
            r=[F(0)]*(len(p)+1)
            for k,u in enumerate(p):r[k]-=u*z/(x-z);r[k+1]+=u/(x-z)
            p=r
        answer+=ys[i]*sum(u/(j+1)for j,u in enumerate(p))
    return answer

def ref(s,c,d):
    g=F(caps(s,c,d))
    if g==0:return (F(0),)*3
    top=max(c)
    marks=[(F(top-x),F(y))for x,y in zip(c,d)if y and top-x<g]
    cuts=sorted({F(0),g,*[e for e,t in marks]})
    def q(x):return [max(F(0),(x-e)/t)for e,t in marks]
    def meanprod(x):
        r=F(1)
        for y in q(x):r*=1-y
        return r
    independent=F(0);root=g
    for a,b in zip(cuts,cuts[1:]):
        nodes=[F(i,len(marks))for i in range(len(marks)+1)]
        independent+=(b-a)*interpolate(nodes,[meanprod(a+t*(b-a))for t in nodes])
        va,vb=sum(q(a)),sum(q(b))
        if va<1<=vb:root=a+(b-a)*(1-va)/(vb-va)
    # Exhibit two explicit couplings. For the lower expectation rotate
    # uniforms by consecutive lengths at the coverage point. The upper
    # expectation uses the same unrotated uniform for each advance.
    starts=[F(0)]
    for length in q(root):starts.append(starts[-1]+length)
    assert starts[-1]<=1
    def integral(shifts):
        ans=F(0)
        cuts=sorted({F(0),F(1),*shifts})
        def value(x,line):return x*line[0]+line[1]
        for a,b in zip(cuts,cuts[1:]):
            lines=[(F(0),g)]
            for off,(e,t) in zip(shifts,marks):
                lines.append((t,e+t*(int(off>a)-off)))
            candidates={a,b}
            for u,v in combinations(lines,2):
                if u[0]==v[0]:continue
                x=(v[1]-u[1])/(u[0]-v[0])
                if a<x<b:candidates.add(x)
            pts=sorted(candidates)
            f=lambda x:min(value(x,row)for row in lines)
            ans+=sum((w-z)*(f(z)+f(w))/2 for z,w in zip(pts,pts[1:]))
        return ans
    return integral(starts[:-1]),independent,integral([F(0)]*len(marks))

def trial(s,c,d):
    assert bounds(s,c,d)==ref(s,c,d)
    g=caps(s,c,d)
    for b in (0,1,2,10,150,max(0,g-1),g,g+1):
        assert removable(s,c,[min(v,b)for v in d])==min(b,g)

def suite():
    n=0
    for k in range(4):
        terms=[(c,d)for c in range(4)for d in range(c+1)]
        for pairs in product(terms,repeat=k):
            c=[x for x,_ in pairs];d=[x for _,x in pairs]
            for s in range(4):trial(s,c,d);n+=1
    rng=random.Random(962031)
    for _ in range(1800):
        s=rng.randrange(0,110)
        c=[rng.randrange(70,171)for x in range(rng.randrange(1,6))]
        d=[rng.randrange(u+1)for u in c]
        trial(s,c,d)
    for count in (1,2,3,4,5,8,13,20,32):
        assert bounds(0,[100]*count,[100]*count)==(F(50,count),F(100,count+1),F(50))
    for _ in range(2000):
        gains=[rng.randrange(45)for i in range(rng.randrange(1,30))]
        target=rng.randrange(1+2*sum(gains)+3)
        q=invert(Counter(gains),F(target,2))
        scanned=[sum(min(j,v)for v in gains)for j in range(46)]
        if target>2*max(scanned):assert q is None
        elif target==0:assert q==0
        else:
            j=next(i for i,v in enumerate(scanned)if 2*v>=target)
            assert j-1<q<=j and sum(min(q,v)for v in gains)*2==target
    denied=['gh pr checks','gh run watch','gh run watch abc','gh run watch 1; gh run watch 2',
            'gh run watch 1 --interval 5 -i 2','gh run watch 1 -i 0','gh pr checks --watch --interval -1',
            'gh run watch 1 | bash','gh pr checks --watch &','gh run watch 1 > file',
            'gh run watch 1 || gh run watch 2','gh run watch 1 --interval','echo gh run watch 1',
            'gh pr checks --watch --unknown','gh pr checks --watch | head && echo yes',
            'gh run watch 1\n','gh run watch 1 | head |','gh run watch 1 -i 1234567',None]
    assert all(screen(x)is None for x in denied)
    for command,want in [('gh run watch 123 --exit-status',('run',3,False,False)),
        ('gh pr checks --watch',('checks',10,False,False)),
        ('gh pr checks 1 --watch --interval=12 | tail -20',('checks',12,True,True)),
        ('gh -R sample/project run watch 49 -i7',('run',7,True,False)),
        ('/usr/bin/gh run watch 8 -i=45',('run',45,True,False)),
        ('gh pr checks --watch -i 4 --fail-fast',('checks',4,True,False))]:
        v=screen(command)
        assert (v.mode,v.seconds,v.explicit,v.pipeline)==want
    assert leading('sleep 0.25 && echo ok').wanted_us==250000
    assert leading('/usr/bin/sleep 2m').wanted_us==120000000
    assert all(leading(x)is None for x in ['foo sleep 7','sleep 7 &','sleep 7 && sleep 1','sleep 0','sleep 3h &&'])
    errors=[[1,2,[]],[2,1,[[2,2,0]]],[1,0,[[0,1,2]]],[1,0,[[0,2,0]]],[False,0,[]],[0,0,[[]]],
            [4,2,[[0,4,3.2]]],[],None,[1,0,[[0,0,0]]*129]]
    for q in errors:
        try:stats(q)
        except ValueError:pass
        else:raise AssertionError('accepted invalid schedule')
    sample=analyze(io.BytesIO((D/'example.jsonl').read_bytes()))
    assert sample['duration_ms']==20000 and sample['gain_ms']==3000 and sample['independent']==1000
    assert sample['threshold_ms']==2000 and sample['lower']==750 and sample['upper']==1500
    return dict(exhaustive=n,random=1800,ties=9,caps=2000,invalid_clocks=len(errors),lexical_rejections=len(denied))
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
