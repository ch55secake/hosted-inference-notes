"""Direct enumeration of achievable threshold classifications on small invented sets."""
from fractions import Fraction as F
from pathlib import Path
import json,random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contrast import LIMIT,decisions,fit,compare

def suite():
    rng=random.Random(938221)
    considered=0
    for _ in range(300):
        data=[]
        for j in range(rng.randrange(1,18)):
            b=rng.randrange(40000);l=rng.randrange(b+1);u=rng.randrange(l,b+1)
            data.append([rng.randrange(10000),rng.randrange(13,181),b,l,u,rng.randrange(20000)])
        scales=fit(data)
        for mode in ('piece','gap','byte'):
            options={F(0),F(1)}
            for g,k,b,l,u,y in data:
                if b:options.add(F(LIMIT-g,b))
                if l:options.add(F(LIMIT-g-k,l))
                if b>l:options.add(F(LIMIT-g-k-l,b-l))
            options={a for a in options if a>=0 and (mode!='gap'or a<=1) and (mode!='piece'or a>=1)}
            def score(a):
                tp=fp=pos=0
                for g,k,b,l,u,y in data:
                    if mode=='byte':guess=g+a*b
                    elif mode=='gap':guess=g+k+l+a*(b-l)
                    else:guess=g+k+min(b,a*l)
                    tp+=guess>=LIMIT and y>=LIMIT
                    fp+=guess>=LIMIT and y<LIMIT
                    pos+=y>=LIMIT
                return (F(2*tp,max(1,pos+tp+fp)),-fp,-a)
            best=max(options,key=score)
            assert scales[mode]==best
            considered+=len(options)
        stats=compare(data,scales)
        for mode,v in stats.items():
            assert v['n']==len(data)==v['tp']+v['fp']+v['tn']+v['fn']
        assert stats['split']['above_formula']==0
        for row in data:
            d=decisions(row,scales)
            assert d['split']<=min(d[k]for k in ('piece','gap','full'))
            assert max(d[k]for k in ('piece','gap','full'))<=sum(row[:3])
    return dict(fits=900,scored=considered)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
