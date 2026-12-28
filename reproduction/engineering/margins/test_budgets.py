"""Independent brute force for trim.py and the exceptional constrained compiler."""
from pathlib import Path
from itertools import product
from collections import Counter
from random import Random
from types import SimpleNamespace
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import budgets,core,trim

def enumerate_plans(rows,bs,cap,t):
    options=[]
    for q in bs:
        layer=[]
        for b in range(min(cap,q.start)+1):
            for a in range(min(cap,len(rows)-q.end)+1):
                lo,hi=q.start-b,q.end+a
                old=rows[lo:hi]
                if not old:continue
                matches=[(i,i+len(old))for i in range(len(rows)-len(old)+1)if rows[i:i+len(old)]==old]
                pad=rows[lo:q.start]+rows[q.end:hi]
                layer.append(((b,a),lo,hi,matches,pad))
        options.append(layer)
    legal={}
    for vector in product(*options):
        if any(a[2]>b[1] for a,b in zip(vector,vector[1:])):continue
        t['layouts']+=1
        # Sum the number of chains ending at each potential occurrence.
        prior={0:1}
        for _,lo,hi,matches,pad in vector:
            prior={end:sum(n for j,n in prior.items() if j<=start)for start,end in matches}
        assert sum(prior.values())>=1
        if sum(prior.values())>1:continue
        t['unique']+=1
        key=tuple(z[0]for z in vector)
        context=[' '+r for z in vector for r in z[4]]
        cost=sum(len((x+'\n').encode())for x in context)
        width=max([len(x.encode())for x in context]or [0])
        wire=len(json.dumps(''.join(x+'\n'for x in context),ensure_ascii=False).encode())-2
        legal[key]=(cost,len(context),wire,width)
        chunks=[SimpleNamespace(ops=tuple(core.body(rows,q,b,a)))for q,(b,a)in zip(bs,key)]
        assert trim.isolate(chunks,[v[1]for v in vector])==(bs,key)
    return legal

def confirm(choice,valid):
    assert bool(valid)==bool(choice)
    if valid:
        minimum=min(v[:2]for v in valid.values())
        assert choice[:2]==minimum==valid[choice.padding][:2]
    return int(bool(valid))

def exercise(rows,edits,cap,rng,t):
    bs=core.group(rows,edits,join=-1)
    legal=enumerate_plans(rows,bs,cap,t)
    t['cases']+=1
    t['has_insertion']+=any(not b.width for b in bs)
    t['has_multiple_blocks']+=len(bs)>1
    reference=core.optimize(rows,bs,cap)
    confirm(reference,legal)
    for trial in range(5):
        length=rng.randrange(2*cap*len(bs)+1)
        toll=rng.randrange(11*cap*len(bs)+1)
        width=rng.randrange(1,9)
        if not trial:length,toll,width=1<<14,1<<16,1<<16
        elif trial==1 and legal:
            _,length,toll,width=rng.choice(list(legal.values()))
        valid={k:v for k,v in legal.items() if v[1]<=length and v[2]<=toll and v[3]<=width}
        selected=budgets.solve(rows,bs,cap,length,toll,width)
        t['budget_found']+=confirm(selected,valid)
        t['budget_checks']+=1
        if selected and selected[:2]!=reference[:2]:t['changed_cost']+=1
        if reference and not selected:t['no_feasible']+=1
        bounds=tuple((rng.randrange(cap+1),rng.randrange(cap+1))for _ in bs)
        if not trial and legal:bounds=rng.choice(list(legal))
        valid={k:v for k,v in legal.items() if all(b<=i and a<=j for (b,a),(i,j)in zip(k,bounds))}
        t['trim_found']+=confirm(trim.trim(rows,bs,bounds,cap),valid)
        t['trim_checks']+=1

def run():
    rng=Random(271220621)
    t=Counter()
    for n in range(1,6):
        for rows in product(['foo','"'],repeat=n):
            for i in range(n+1):
                for m in range(min(1,n-i)+1):
                    for cap in (1,2):exercise(rows,[(i,m,('y',))],cap,rng,t)
    for _ in range(1200):
        n=rng.randrange(3,12)
        rows=tuple(rng.choices(['','\t','"','🐢','x','\\','長','abcde'][:rng.randint(1,8)],k=n))
        changes=[(i,rng.randrange(2) if i<n else 0,('new',))
                 for i in sorted(rng.sample(range(n+1),rng.randint(2,3)))]
        exercise(rows,changes,rng.choice((1,2,2,3)),rng,t)
    for _ in range(250):
        items=[tuple(rng.randint(1,9)for _ in range(3))+(i,)for i in range(25)]
        out=budgets.skyline(items)
        expected=[x for x in sorted(items)if not any(y<x and all(a<=b for a,b in zip(y[:3],x[:3]))for y in items)]
        assert out==expected
        t['skyline']+=1
    rows=('A','X','B','X','C');bs=core.group(rows,[(1,1,('Z',))])
    for kw in ({'visits':0},{'bucket_limit':1}):
        try:budgets.solve(rows,bs,2,10,100,30,**kw)
        except budgets.SearchLimit:t['limits']+=1
        else:raise AssertionError()
    assert t['changed_cost'] and t['has_multiple_blocks']
    return dict(t)
if __name__=='__main__':
    out=json.dumps(run(),sort_keys=True,indent=2)+'\n'
    if '--check'in sys.argv:assert out==(HERE/'budget-controls.json').read_text()
    print(out,end='')
