"""Reorder disjoint pieces of real public changes with a known target.

The portable input has file-local row equality labels and no program text.
Only compares positions and whole-file results in memory.
"""
from __future__ import annotations
from pathlib import Path
import sys,json,gzip,hashlib,statistics
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from correspond import align,Refusal
from metrics import tracked_pairs,summary,match_one
from extremes import agree

def replay():
    data=(HERE.parent/'public'/'changes.json.gz').read_bytes()
    assert hashlib.sha256(data).hexdigest()=='3ced347da369b37631a86e44acd7c4983354033b75125fd059e63b5ad15d549c'
    packed=json.loads(gzip.decompress(data))
    assert len(packed)==119
    for stage,lang,group,task,old,parts,blank,pin in packed:
        # Recode exact labels to nonblank and blank strings, preserving equality.
        nonspace=lambda v:str(v)if v not in blank else ' '*v
        convert=lambda xs:tuple(map(nonspace,xs))
        y,_=tracked_pairs(old,parts)
        assert hashlib.sha256(json.dumps(y,separators=(',',':')).encode()).hexdigest()==pin
        assert len(set(old+list(y)))==len(set(convert(old)+convert(y)))
        yield (stage,lang,group,task),convert(old),tuple((a,b,convert(z))for a,b,z in parts),convert(y)

def locations(x,y,a,k,margin=0):
    p=max(0,a-margin);q=min(len(x),a+k+margin)
    body=x[p:q]
    return [j+(a-p)for j in range(len(y)-len(body)+1)if y[j:j+len(body)]==body]

def via_path(x,y,a,k,mu):
    if not k:
        i=mu.get(a-1)if a else -1
        j=mu.get(a)if a<len(x)else len(y)
        return j if i is not None and j==i+1 else None
    j=mu.get(a)
    if j is None:return None
    return j if all(mu.get(a+i)==j+i for i in range(k))else None

def placements(x,y,a,k,r):
    hits=locations(x,y,a,k)
    pos=dict(absolute=a if a+k<=len(y)else None,unchanged=a if x==y else None,
             same=a if a in hits else None,first=hits[0] if hits else None,
             unique=hits[0]if len(hits)==1 else None)
    for w in [1,3]:
        loc=locations(x,y,a,k,w)
        pos['margin'+str(w)]=loc[0]if len(loc)==1 else None
    pos['single']=pos['forced']=None
    if r is not None:
        pos['single']=via_path(x,y,a,k,match_one(r,x,y))
        pos['forced']=via_path(x,y,a,k,r.pairs())
    pos['hybrid']=pos['unique']if pos['unique']is not None else pos['forced']
    return pos,len(hits)

def one(x,pieces,expected,drop):
    a,k,add=pieces[drop];target=a+sum(len(v)-m for p,m,v in pieces[:drop])
    y,truth=tracked_pairs(x,pieces[:drop]+pieces[drop+1:])
    def apply(j):return y[:j]+add+y[j+k:]
    assert y[target:target+k]==x[a:a+k] and apply(target)==expected
    if k:assert all(truth[i]==target+i-a for i in range(a,a+k))
    # Separate source-slice control. Right-to-left application keeps source coordinates stable.
    verify=x
    for idx in reversed(range(len(pieces))):
        if idx==drop:continue
        b,l,w=pieces[idx];verify=verify[:b]+w+verify[b+l:]
    assert verify==y
    result=Counter(cases=1,empty=not k,old=k,added=len(add),shifted=a!=target,prior_unchanged=x==y,noop=y==expected)
    try:r=align(x,y)
    except Refusal as e:
        r=None;order='refused';result['decline_'+str(e)]+=1
    if r is not None:
        assert r.matches>=len(truth)
        order='minimal'if r.matches==len(truth)else'nonminimal'
        result['reverse_comparisons']=agree(x,y,r)
        result.update(work=r.probes,ambiguous=r.forced<r.matches,surplus=r.matches-len(truth))
    result[order]+=1
    loc,nh=placements(x,y,a,k,r)
    loc['record']=target
    assert nh>0
    result['multiple']=nh>1
    for name,j in loc.items():
        if j is not None:
            assert 0<=j<=len(y)-k
            if name!='absolute':assert x[a:a+k]==y[j:j+k]
            if name=='forced'and order=='minimal':assert j==target
        result[name+'_correct']=j==target
        result[name+'_wrong']=j is not None and j!=target
        result[name+'_result']=j is not None and apply(j)==expected
        result[name+'_bad']=j is not None and apply(j)!=expected
        result[name+'_pass']=j is None
        assert result[name+'_correct']+result[name+'_wrong']+result[name+'_pass']==1
        assert result[name+'_bad']<=result[name+'_wrong']
    for method in ('unique','margin1','margin3','single'):
        result[method+'_alone']=loc[method]==target and loc['forced']!=target
        result['forced_over_'+method]=loc[method]!=target and loc['forced']==target
    kinds=['pending','insertion' if not k else 'body','shifted'if target!=a else'fixed',order,
          'multiple' if nh>1 else 'unique','insert_shifted'if not k and a!=target else 'insert_fixed' if not k else 'body_shifted' if target!=a else 'body_fixed']
    return kinds,result

def compute():
    aligned=defaultdict(lambda:defaultdict(Counter))
    pending=defaultdict(lambda:defaultdict(Counter))
    for index,(meta,x,pieces,y)in enumerate(replay()):
        stage,lang,group,task=meta
        slices=['all',stage,lang]
        z,truth=tracked_pairs(x,pieces)
        assert y==z
        rows=defaultdict(Counter)
        rr=summary(rows,'align',x,y,truth)
        if rr is not None:agree(x,y)
        for s in slices:
            for k,v in rows.items():aligned[s][k].update(v)
            aligned[s]['changes'].update(pieces=len(pieces),multiple=len(pieces)>1,single=len(pieces)==1)
        if len(pieces)<2:continue
        for d in range(len(pieces)):
            names,c=one(x,pieces,y,d)
            for s in ['all',stage,lang]:
                for key in names if s=='all'else ['pending','body','insertion','shifted','nonminimal']:
                    if key in names:pending[s+'.'+key][(group,task,index)].update(c)
    scores={}
    methods=['absolute','same','unique','margin1','margin3','single','forced','hybrid','record']
    for label,d in pending.items():
        tot=Counter()
        for c in d.values():tot.update(c)
        projects=set(g for g,t,i in d);jobs=set(t for g,t,i in d)
        tab={};n=tot['cases']
        for method in methods:
            k=method+'_correct'
            projs={g:sum(v[k] for (p,t,i),v in d.items()if p==g)for g in projects}
            work={g:sum(v['cases'] for (p,t,i),v in d.items()if p==g)for g in projects}
            skips=[(tot[k]-projs[g])/(n-work[g])for g in projects if work[g]<n]
            per=[sum(v[k]for (g,x,i),v in d.items()if t==x)/sum(v['cases']for (g,x,i),v in d.items()if t==x) for t in jobs]
            tab[method]=dict(equal_task=round(statistics.mean(per),8),
                omit_project=[round(f(skips),8)for f in (min,max)]if skips else [],
                largest=round(max(projs.values())/tot[k],8)if tot[k] else 0,
                affected_projects=len(set(g for (g,t,i),v in d.items()if v[method+'_wrong'])))
        scores[label]=dict(files=len(d),issues=len(jobs),projects=len(projects),counts=tot,concentration=tab)
    return dict(files=aligned,pending=scores)

def controls():
    # Same endpoints, two distinct surviving targets. No version-only resolver can always tell.
    x=tuple('aa');y=tuple('aaa')
    assert tracked_pairs(x,[(0,0,('a',))])[0]==tracked_pairs(x,[(2,0,('a',))])[0]==y
    assert align(x,y).forced==0
    x=tuple('ab')
    y,m=tracked_pairs(x,[(0,0,tuple('ab')),(1,1,('c',))])
    assert y==tuple('abac') and m=={0:2}
    assert align(x,y).pairs()=={0:0,1:1}
    assert y[:2]+tuple('x')+y[3:]!=tuple('x')+y[1:]
    # Repeated or blank bodies, pure insertion and mixed scopes.
    x=tuple('aba bba ')
    parts=((0,0,(' ',)),(1,2,()),(5,1,('c',)),(8,0,('a',)))
    y,m=tracked_pairs(x,parts)
    for d in range(4):one(x,parts,y,d)
    return dict(equal_endpoints=True,nonminimum_counterexample=True,synthetic=4)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(dict(controls=controls(),**compute()),sort_keys=True,indent=2))
