"""Independent exhaustive legal displacement and cost oracle for the contextual patch compiler."""
from itertools import product,combinations
from pathlib import Path
import random,sys,os,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import group,serialize,optimize,uniform,ztable

def test_one(rows,edits,cap,t,merge=-1):
    bs=group(rows,edits,merge)
    n=len(rows)
    allowed=[]
    for piece in bs:
        opt=[]
        for start in range(max(0,piece.start-cap),piece.start+1):
            for end in range(piece.end,min(n,piece.end+cap)+1):
                if start==end:continue
                template=rows[start:end]
                choices=[(x,x+len(template))for x in range(n-len(template)+1)if rows[x:x+len(template)]==template]
                cost=sum(len((' '+rows[x]+'\n').encode()) for x in range(start,end) if not piece.start<=x<piece.end)
                opt.append((start,end,cost,choices))
        allowed.append(opt)
    sols={};strong={}
    for items in product(*allowed):
        if any(u[1]>v[0]for u,v in zip(items,items[1:])):continue
        t['layouts']+=1
        diff=0
        def plans(j,low,d):
            if j==len(items):
                yield d
            else:
                for x,y in items[j][3]:
                    if x>=low:yield from plans(j+1,y,d+int(x!=items[j][0]))
        counts=list(plans(0,0,0))
        t['vectors']+=len(counts)
        assert counts.count(0)==1
        assert (len(counts)>1)==(1 in counts)
        if len(counts)>1:continue
        pad=tuple((p.start-i,j-p.end)for p,(i,j,_,_)in zip(bs,items))
        value=sum(z for i,j,z,_ in items),sum(i+j for i,j in pad)
        sols[pad]=value
        if all(len(x[-1])==1 for x in items):strong[pad]=value
    for independent,reference in [(False,sols),(True,strong)]:
        r=optimize(rows,bs,cap,independent)
        assert bool(r)==bool(reference)
        if r:
            assert r.padding in reference
            assert r[:2]==min(reference.values())==reference[r.padding]
            patch=serialize(rows,bs,r.padding)
            inner=sum(len((o+b+'\n').encode()) for p in bs for o,b in p.ops)
            literal='*** Begin Patch\n*** Update File: unit.txt\n'+'@@\n'*len(bs)+'*** End Patch\n'
            assert len(patch.encode())==len(literal.encode())+inner+r.price
        t['checks']+=1
        t['optimal']+=bool(r)
    if not strong and sols:t['ordering_required']+=1
    if strong and min(sols.values())<min(strong.values()):t['cheaper']+=1
    t['cases']+=1
    t['insertion_cases']+=any(not m for i,m,z in edits)
    t['zero_width']+=any(not b.width for b in bs)
def tiny():
    t=Counter()
    for n in range(0,6):
        for rows in product(['','😸'],repeat=n):
            for width in range(4):
                for pat in product(['','😸'],repeat=width):
                    expected=[]
                    for j in range(n+1):
                        u=0
                        while u<width and j+u<n and rows[j+u]==pat[u]:u+=1
                        expected.append(u)
                    assert ztable(pat,rows)==expected
            locs=[(p,w,('r',))for p in range(n+1)for w in range(min(2,n-p)+1)]
            for k in (1,2):
                for edit in combinations(locs,k):
                    if k==2 and (edit[1][0]<edit[0][0]+edit[0][1] or edit[0][0]==edit[1][0]):continue
                    for cap in (0,1,2):test_one(rows,edit,cap,t)
    return t
def random():
    from random import Random
    rng=Random(2712202661);t=Counter()
    for i in range(1200):
        n=rng.randrange(1,17)
        rows=tuple(rng.choices(['a','b','長',' '][:rng.randint(1,4)],k=n))
        edits=[]
        for pos in sorted(rng.sample(range(n+1),rng.randint(1,min(n+1,4)))):
            if edits and edits[-1][0]+edits[-1][1]>pos:continue
            m=rng.randint(0,min(n-pos,3))
            insert=('different',) if not m or rng.randrange(2) else ()
            edits.append((pos,m,insert))
        test_one(rows,edits,3,t,6 if i%2 else 0)
    for n in (7,8,9,16,24,32):
        for ch in ['a','bbb','你好']:
            rows=(ch,)*n
            test_one(rows,((0,0,('p',)),(n-1,1,())),8,t,6)
    return t
def fixed():
    for s,events,n in [('ab',[(0,1,()),(1,1,('c',))],1),('abcdefgh',[(0,1,()),(7,1,())],1),
                    ('abcdefghi',[(0,1,()),(8,1,())],2),('',[(0,0,('add',))],1)]:
        assert len(group(tuple(s),events))==n
    for x in [(),((0,0,()),),((-1,1,('x',)),),((0,2,()),),((0,1,()),(0,1,()))]:
        try:group(('q',),x)
        except ValueError:continue
        raise AssertionError('invalid coordinate admitted')
    return 9
if __name__=='__main__':
    os.umask(0o077)
    out=dict(fixed=fixed(),tiny=tiny(),random=random())
    raw=(json.dumps(out,indent=2,sort_keys=True)+'\n').encode()
    dest=Path(__file__).resolve().parent/'controls.json'
    if '--write'in sys.argv:dest.write_bytes(raw)
    if '--check'in sys.argv:assert dest.read_bytes()==raw
    print(json.dumps(out,sort_keys=True))
