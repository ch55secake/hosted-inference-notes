"""Paired and assignment-based accounting for the static checker trials. Python standard library."""
import itertools,json,math,statistics,sys
from fractions import Fraction
from pathlib import Path
from collections import Counter,defaultdict
from random import Random
BASE=Path(__file__).resolve().parents[1]/'aggregate'
SEED=56120727
ARMS=('manual','choice','attached')
RUNS=20000
RATES=('assistant','elapsed_s','including_setup','session_s','tools','tools_patched','post_patch','post_work','checks',
       'manual_calls','tool_bytes','context_total','input','cached','output','reasoning','out_total')
KEYS=set(RATES)|set('steps read grep glob errors write_cache success timeout solved valid public scope current_pass latest later missed stale emitted stages manual choice attached checks_s check_bytes changed verify_s setup_s plain alias failed_patches unavailable additional multi mix wrong_tree complete matched hits ambiguous uncertain declared unconfirmed answer claimed_wrong smoke_passed smoke_total hidden_passed hidden_total'.split())
WAIT=(1,5,15,30,60)
def clean(q):return round(q,9)if isinstance(q,float)else q
def div(n,d):return clean(n/d)if d else None
def interval(values):
    v=sorted(values)
    return [clean(v[int(p*(len(v)-1))]) for p in (.025,.975)]if v else None
def sign(d):
    lower=sum(i<0 for i in d);higher=sum(i>0 for i in d);n=lower+higher
    return dict(fewer=lower,ties=len(d)-n,more=higher,p=clean(min(1,2*sum(math.comb(n,j) for j in range(min(lower,higher)+1))/2**n)))
def fold(block):
    o={k:clean(sum(r[k]for r in block)) for k in sorted(KEYS)}
    o['n']=len(block)
    o['per_pass']={k:div(o[k],o['success'])for k in RATES}
    o['medians']={k:statistics.median(r[k] for r in block)for k in ('assistant','elapsed_s','post_patch','input','output','checks','tools')}
    o['public_hidden_fail']=sum(r['public']and r['hidden_passed']<r['hidden_total']for r in block)
    o['claims']=dict(Counter(r['claim']for r in block))
    o['adoption']={k:sum(r[k]>0 for r in block)for k in ('manual','choice','attached','plain','multi','mix','stale','errors','failed_patches','post_work')}
    o['latency']={}
    for t in WAIT:
        o['latency'][str(t)]=dict(seconds=clean(o['elapsed_s']+o['checks']*t),
                per_pass=div(o['elapsed_s']+o['checks']*t,o['success']),
                over240=sum(r['session_s']+t*r['checks']>240 for r in block))
    return o
def conditional(cases,a,b,key):
    """Condition on the third arm's period. Each pair of remaining orientations may flip."""
    c=next(i for i in ARMS if i not in (a,b))
    groups=defaultdict(list)
    for trial in cases:groups[trial[c]['family'],trial[c]['period']].append(trial)
    assert all(len(g)==2 and g[0][a]['period']==g[1][b]['period'] and g[0][b]['period']==g[1][a]['period']for g in groups.values())
    paired=list(groups.values())
    vals=[]
    for x in itertools.product((False,True),repeat=len(paired)):
        u=v=m=n=0
        for flip,pair in zip(x,paired):
            for trial in pair:
                i,j=(trial[b],trial[a])if flip else(trial[a],trial[b])
                u+=Fraction(str(i[key]));v+=Fraction(str(j[key]))
                m+=i['success'];n+=j['success']
        vals.append(abs(u/m-v/n)if m*n else None)
    valid=[q for q in vals if q is not None]
    p=div(sum(q>=vals[0] for q in valid),len(valid)) if len(vals)==len(valid) else None
    return dict(count=len(vals),valid=len(valid),two_sided=p)
def compare(cases,a,b,reps):
    x=[r[a]for r in cases];y=[r[b]for r in cases]
    sx=[r['success']for r in x];sy=[r['success']for r in y]
    n=len(x);a0=sum(sx);b0=sum(sy)
    sol=[(sum(map(sx.__getitem__,i)),sum(map(sy.__getitem__,i)))for i in reps]
    q=dict(gained=[i['case']for i,j in zip(x,y)if i['success']>j['success']],
           lost=[i['case']for i,j in zip(x,y)if i['success']<j['success']],delta=div(a0-b0,n),
           interval=interval([(p-r)/n for p,r in sol]),sign=sign([p-r for p,r in zip(sx,sy)]))
    out={'quality':q}
    for k in RATES:
        ag=[r[k] for r in x];bg=[r[k]for r in y]
        u=sum(ag);v=sum(bg)
        changes=[]
        for ids,(p,r) in zip(reps,sol):
            if not p*r:continue
            d=sum(map(bg.__getitem__,ids))
            if d:changes.append(sum(map(ag.__getitem__,ids))*r/(d*p)-1)
        without=[(u-ag[i])*(b0-sy[i])/((v-bg[i])*(a0-sx[i]))-1 for i in range(n)
             if a0>sx[i] and b0>sy[i] and v>bg[i]]
        diff=[p-q for p,q in zip(ag,bg)]
        out[k]=dict(change=clean((u*b0)/(v*a0)-1)if a0*b0*v else None,
            delta=clean(u/a0-v/b0)if a0*b0 else None,interval=interval(changes),valid=len(changes),
            omit=[clean(min(without)),clean(max(without))] if without else None,omissions=len(without),
            sign=sign(diff),both=sign([d for i,d in enumerate(diff)if sx[i]*sy[i]]))
        if k in ('assistant','elapsed_s'):out[k]['conditional']=conditional(cases,a,b,k)
    def better(o):return o['change'] is not None and o['change']<0 and o['omissions']==n and o['omit'][1]<0
    out['consistent']=a0>=b0 and better(out['assistant'])
    o=out['checks']['delta'];t=out['elapsed_s']['delta']
    out['extra_s_at_equality']=clean(-t/o) if o and t is not None else None
    return out
def analyze(raw,reps=RUNS):
    cases=defaultdict(dict)
    assert len(raw)==36
    for j,r in enumerate(raw):
        assert r['order']==j+1 and r['period']==1+j//12 and r['arm']in ARMS
        assert r['family'] in ('rt','tbl') and r['case'].startswith(r['family']+'_')
        assert r['arm']not in cases[r['case']]
        assert r['steps']<=r['assistant']<=16 and r['post_work']<=r['post_patch']<=r['assistant']
        assert r['tools']==r['manual_calls']+r['tools_patched']+r['read']+r['grep']+r['glob']
        assert r['checks']==sum(r[a]for a in ARMS) and r['plain']+r['alias']==r['tools_patched']
        assert r['matched']<=r['emitted']==r['hits']<=r['checks']
        assert r['latest']<=r['complete'] and r['current_pass']==r['latest']*r['public']
        assert r['public']==int(r['valid']and r['smoke_passed']==r['smoke_total']==6)
        assert r['claim']in ('pass','none','fail','uncertain')and r['declared']==int(r['claim']=='pass')
        assert r['unconfirmed']==int(r['claim']=='pass' and not r['current_pass'])
        assert r['success']==r['solved']*r['current_pass']
        assert r['success']<=r['valid'] and r['success']<=r['scope'] and r['success']<=1-r['timeout']
        assert r['passed']==r['smoke_passed']+r['hidden_passed']<=r['total']
        assert not r['solved']or r['passed']==r['total']
        assert r['context_total']==r['input']+r['cached']+r['write_cache']
        assert abs(r['elapsed_s']-r['session_s']-r['verify_s'])<0.000002
        cases[r['case']][r['arm']]=dict(r,including_setup=r['elapsed_s']+r['setup_s'],out_total=r['output']+r['reasoning'])
    assert len(cases)==12
    cs=[cases[k]for k in sorted(cases)]
    for c in cs:
        assert set(c)==set(ARMS) and {r['period']for r in c.values()}=={1,2,3}
        assert len({(r['family'],r['bytes'],r['total'])for r in c.values()})==1
    families={f:[c for c in cs if c['manual']['family']==f]for f in ('rt','tbl')}
    for f,sub in families.items():
        assert len(sub)==6 and set(tuple(c[k]['period']for k in ARMS)for c in sub)==set(itertools.permutations((1,2,3)))
    def totals(pop):return {a:fold([c[a]for c in pop])for a in ARMS}
    rng=Random(SEED);draws=[rng.choices(range(len(cs)),k=len(cs))for _ in range(reps)]
    o=dict(seed=SEED,draws=reps,totals=totals(cs),families={f:totals(q)for f,q in families.items()},
      periods={str(k):{a:fold([c[a]for c in cs if c[a]['period']==k])for a in ARMS}for k in (1,2,3)},pairs={})
    for a,b in [('attached','manual'),('choice','manual'),('attached','choice')]:
        agg=compare(cs,a,b,draws)
        agg['families']={f:compare(sub,a,b,[])for f,sub in families.items()}
        agg['screen']=bool(agg['quality']['delta']>=0 and agg['assistant']['change'] is not None and
           agg['assistant']['change']<=-.1 and agg['elapsed_s']['change']<=0 and
           all(z['consistent']for z in agg['families'].values()))
        o['pairs'][a+'_vs_'+b]=agg
    return o
def test():
    assert sign([0,0,1,-1])==dict(fewer=1,ties=2,more=1,p=1)
    assert sign([1]*12)['p']==.000488281
    assert interval([]) is None and interval([1,2,3])==[1,2]
    cases=[]
    for f in ('rt','tbl'):
        for k,perm in enumerate(itertools.permutations(ARMS)):
            cases.append({a:dict({k:(3 if a=='manual'else 2)for k in RATES},case=f+str(k),success=1,family=f,period=i+1)for i,a in enumerate(perm)})
    q=compare(cases,'attached','manual',[list(range(12))])
    assert q['assistant']['change']==-.333333333 and q['assistant']['conditional']==dict(count=64,valid=64,two_sided=.03125)
    cases[0]['attached']['success']=0
    q=compare(cases,'attached','manual',[[0]*12,[1]*12])
    assert q['assistant']['change']==-.272727273 and q['assistant']['valid']==1 and q['quality']['lost']==['rt0']
    for c in cases:c['attached']['success']=0
    q=compare(cases,'attached','manual',[[0]*12])
    assert q['assistant']['change']is None and q['assistant']['conditional']['two_sided']is None
if __name__=='__main__':
    test()
    if '--test'in sys.argv:print('Paired controls, assignments, complete and missing denominators passed.');sys.exit(0)
    source=Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!='--check' else BASE/'verification.json'
    path=source.with_name('verification-summary.json')
    out=analyze(json.loads(source.read_bytes()))
    payload=(json.dumps(out,sort_keys=True,allow_nan=False,indent=2)+'\n').encode()
    if '--check'in sys.argv:assert path.read_bytes()==payload
    else:path.write_bytes(payload)
    for a,c in out['totals'].items():print(a,*[c[k]for k in ('n','solved','success','assistant','tools','checks','elapsed_s','post_patch','input','cached','output','reasoning')])
    for pair,c in out['pairs'].items():print(pair,c['screen'],c['assistant']['change'],c['assistant']['interval'],c['elapsed_s']['change'],c['elapsed_s']['interval'])
