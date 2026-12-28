"""Primary guide study comparisons. Reads only a released CSV. No external dependencies."""
from fractions import Fraction
import collections,csv,json,itertools,math,random,statistics,sys
from pathlib import Path
GROUPS=('Click','more-itertools','packaging')
SEED=2026122749
def bounds(a):
    v=sorted(y for y in a if y is not None)
    return [min(v),statistics.median(v),max(v)] if v else None
def pctile(a,p):
    if not a:return None
    f=(len(a)-1)*p
    return a[int(f)]+(a[math.ceil(f)]-a[int(f)])*(f-int(f))
def ratio(v,key='input',exact=False):
    s=sum(a['success'] for a in v)
    if not s:return None
    n=sum(a[key] for a in v)
    return Fraction(n,s) if exact else n/s
def delta(pairs,key='input',percent=False,exact=False):
    full,short=(ratio(v,key,exact=exact) for v in zip(*pairs))
    if full is None or short is None:return None
    if percent:return 100*(short/full-1) if full else None
    return short-full
def estimate(rows):
    assert len(rows)==24 and len(set(x['order'] for x in rows))==24
    cases={}
    for r in rows:
        assert r['arm'] in ('full','compact') and r['period'] in (1,2) and r['project'] in GROUPS
        assert r['success'] in (0,1) and r['input']>=0
        cases.setdefault(r['task'],{})[r['arm']]=r
    seq=[(v['full'],v['compact']) for k,v in sorted(cases.items())]
    assert all(a['project']==b['project'] and a['period']!=b['period'] for a,b in seq)
    by=[[p for p in seq if p[0]['project']==g] for g in GROUPS]
    assert all(len(block)==4 and sum(a['period']==1 for a,b in block)==2 for block in by)
    orders=[[tuple(sorted(x,key=lambda a:a['period'])) for x in block] for block in by]
    arrangements=list(itertools.combinations(range(4),2))
    exact=[]
    observed=delta(seq,exact=True)
    for allocations in itertools.product(arrangements,repeat=3):
        trial=[x if i in alloc else x[::-1] for group,alloc in zip(orders,allocations) for i,x in enumerate(group)]
        exact.append(delta(trial,exact=True))
    assert len(exact)==216 and observed in exact and collections.Counter(x for x in exact if x is not None)==collections.Counter(-x for x in exact if x is not None)
    answer={'difference':float(observed) if observed is not None else None,'percent':delta(seq,percent=True),'total':len(exact),'undefined':exact.count(None)}
    if observed is not None and None not in exact:
        extreme=sum(abs(x)>=abs(observed) for x in exact)
        answer.update(extreme=extreme,p=extreme/len(exact))
    rng=random.Random(SEED)
    boot=[delta([rng.choice(block) for block in by for _ in range(4)],percent=True) for _ in range(20000)]
    finite=sorted(x for x in boot if x is not None)
    answer['interval']=[pctile(finite,p) for p in (.025,.975)]
    answer['undefined_bootstrap']=boot.count(None)
    answer['without_issue']={a['task']:delta(seq[:i]+seq[i+1:],percent=True) for i,(a,b) in enumerate(seq)}
    answer['without_project']={g:delta([pair for pair in seq if pair[0]['project']!=g],percent=True) for g in GROUPS}
    answer['project']={g:delta(v,percent=True) for g,v in zip(GROUPS,by)}
    answer['period_order']={str(t):delta([p for p in seq if p[0]['period']==t],percent=True) for t in (1,2)}
    answer['quality']=dict(collections.Counter(f"{a['success']}{b['success']}" for a,b in seq))
    answer['initial_change']=bounds([b['initial']-a['initial'] for a,b in seq])
    answer['wins']={k:[sum((b[k]-a[k])*s>0 for a,b in seq) for s in (-1,1)] for k in ['input','elapsed_s','steps','cg']}
    totals='success passed total steps tools cg read grep glob errors input cached write_cache initial context_total output reasoning cold_s elapsed_s session_s init_s index_bytes'.split()
    for arm,armrows in zip(('full','compact'),zip(*seq)):
        answer[arm]={'totals':{k:sum(x[k] for x in armrows) for k in totals},
                     'medians':{k:statistics.median(x[k] for x in armrows) for k in ('initial','peak_in','elapsed_s','init_s','index_bytes')},
                     'per_pass':{k:ratio(armrows,k) for k in totals},'any_cg':sum(x['cg']>0 for x in armrows),
                     'first_cg':sum(x['first_tool']=='codegraph_codegraph_explore' for x in armrows)}
    return answer
def parse(path):
    result=[]
    with Path(path).open(newline='') as f:
        for r in csv.DictReader(f):
            for k in ('order period success passed total steps tools cg read grep glob errors input cached write_cache initial context_total output reasoning peak_in index_bytes').split():
                r[k]=int(r[k])
            for k in ('cold_s','elapsed_s','session_s','init_s'):r[k]=float(r[k])
            assert r['context_total']==r['input']+r['cached']+r['write_cache']
            result.append(r)
    return result
def tests():
    def fake(winner):
        return [dict(project=g,task=str(j)+str(i),order=j*4+i+1+12*m,period=1+(i%2) if m==0 else 2-(i%2),
                     arm=['full','compact'][m],success=1,first_tool='read',input=8-m*winner,initial=8-m*winner,
                     **{k:1 for k in 'passed total steps tools cg read grep glob errors cached write_cache context_total output reasoning cold_s elapsed_s session_s init_s index_bytes peak_in'.split()})
                for j,g in enumerate(GROUPS) for i in range(4) for m in range(2)]
    assert estimate(fake(0))['p']==1
    a=estimate(fake(2))
    assert a['interval']==[-25,-25] and a['extreme']==2 and a['total']==216
    f=fake(0)
    for r in f:r['success']=0
    b=estimate(f)
    assert b['undefined']==216 and b['undefined_bootstrap']==20000 and b['difference'] is None and 'p' not in b
    print('equal, strict improvement, no finite ratio and both allocation directions verified')
if __name__=='__main__':
    if sys.argv[1:] == ['--test']:tests()
    else:print(json.dumps(estimate(parse(sys.argv[1])),allow_nan=False,sort_keys=True,indent=2))
