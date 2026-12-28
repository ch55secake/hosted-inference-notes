"""Paired accounting for the optional static inspection trials. Python standard library."""
import itertools,json,math,statistics,sys
from fractions import Fraction
from pathlib import Path
from collections import Counter,defaultdict
from random import Random
BASE=Path(__file__).resolve().parents[1]/'aggregate'
SEED=56120728
ARMS=('manual','choice','attached')
RUNS=20000
RATES=('assistant','elapsed_s','including_setup','session_s','tools','tools_patched','post_patch','post_work','checks',
       'manual_calls','tool_bytes','context_total','input','cached','output','reasoning','out_total')
KEYS=set(RATES)|set('steps read grep glob errors write_cache success timeout behavior public approved current_pass latest stale stages manual choice attached checks_s changed verify_s static_s setup_s plain alias failed_patches failed_reports unavailable additional multi fixed complete matched hits ambiguous uncertain claimed test_claim unsupported passed total'.split())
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
    o['public_hidden_fail']=sum(r['public']and not r['behavior']for r in block)
    o['behavior_only']=sum(r['behavior']and not r['public']for r in block)
    o['claims']=dict(Counter(r['claim']for r in block))
    o['adoption']={k:sum(r[k]>0 for r in block)for k in ('manual','choice','attached','plain','multi','stale','errors','failed_patches','post_work')}
    o['latency']={}
    for t in WAIT:
        o['latency'][str(t)]=dict(seconds=clean(o['elapsed_s']+o['checks']*t),
                per_pass=div(o['elapsed_s']+o['checks']*t,o['success']),
                over240=sum(r['session_s']+t*r['checks']>240 for r in block))
    return o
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
    def better(o):return o['change'] is not None and o['change']<0 and o['omissions']==n and o['omit'][1]<0
    out['consistent']=a0>=b0 and better(out['assistant'])
    out['direction']=bool(out['assistant']['change'] is not None and out['assistant']['change']<0)
    o=out['checks']['delta'];t=out['elapsed_s']['delta']
    out['extra_s_at_equality']=clean(-t/o) if o and t is not None else None
    return out
def analyze(raw,reps=RUNS):
    cases=defaultdict(dict)
    assert len(raw)==18
    for j,r in enumerate(raw):
        assert r['order']==j+1 and r['period']==1+j//6 and r['arm']in ARMS
        assert r['family'] in ('existing','new')
        assert r['arm']not in cases[r['case']]
        assert r['steps']<=r['assistant']<=16 and r['post_work']<=r['post_patch']<=r['assistant']
        assert r['tools']==r['manual_calls']+r['tools_patched']+r['read']+r['grep']+r['glob']
        assert r['checks']==sum(r[a]for a in ARMS) and r['plain']+r['alias']==r['tools_patched']
        assert r['matched']<=r['hits']<=r['checks']
        assert r['latest']<=r['complete'] and r['current_pass']==r['latest']*r['public']
        assert r['claim']in ('pass','fail','none','untested','unsure','tests')
        assert r['success']==r['behavior']*r['public']
        assert r['success']<=r['approved'] and r['success']<=1-r['timeout']
        assert r['passed']<=r['total']==16
        assert not r['behavior']or r['passed']==r['total']
        assert r['context_total']==r['input']+r['cached']+r['write_cache']
        assert abs(r['elapsed_s']-r['session_s']-r['verify_s']-r['static_s'])<0.000002
        cases[r['case']][r['arm']]=dict(r,including_setup=r['elapsed_s']+r['setup_s'],out_total=r['output']+r['reasoning'])
    assert len(cases)==6
    cs=[cases[k]for k in sorted(cases)]
    for c in cs:
        assert set(c)==set(ARMS) and {r['period']for r in c.values()}=={1,2,3}
        assert len({(r['family'],r['bytes'],r['total'])for r in c.values()})==1
    families={f:[c for c in cs if c['manual']['family']==f]for f in ('existing','new')}
    for f,sub in families.items():
        assert len(sub)==3 and all(sorted(c[k]['period'] for c in sub)==[1,2,3] for k in ARMS)
    assert set(tuple(c[k]['period']for k in ARMS)for c in cs)==set(itertools.permutations((1,2,3)))
    def totals(pop):return {a:fold([c[a]for c in pop])for a in ARMS}
    rng=Random(SEED);draws=[rng.choices(range(len(cs)),k=len(cs))for _ in range(reps)]
    o=dict(seed=SEED,draws=reps,totals=totals(cs),families={f:totals(q)for f,q in families.items()},
      periods={str(k):{a:fold([c[a]for c in cs if c[a]['period']==k])for a in ARMS}for k in (1,2,3)},pairs={})
    for a,b in [('choice','manual'),('attached','manual'),('attached','choice')]:
        agg=compare(cs,a,b,draws)
        agg['families']={f:compare(sub,a,b,[])for f,sub in families.items()}
        agg['screen']=bool(agg['quality']['delta']>=0 and agg['assistant']['change'] is not None and
           agg['assistant']['change']<=-.1 and agg['elapsed_s']['change']<=0 and
           not o['totals'][a]['unsupported']and all(z['direction']for z in agg['families'].values()))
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
    assert q['assistant']['change']==-.333333333
    cases[0]['attached']['success']=0
    q=compare(cases,'attached','manual',[[0]*12,[1]*12])
    assert q['assistant']['change']==-.272727273 and q['assistant']['valid']==1 and q['quality']['lost']==['rt0']
    for c in cases:c['attached']['success']=0
    q=compare(cases,'attached','manual',[[0]*12])
    assert q['assistant']['change']is None
if __name__=='__main__':
    test()
    if '--test'in sys.argv:print('Paired controls, complete and missing denominators passed.');sys.exit(0)
    source=Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!='--check' else BASE/'code-verification.json'
    path=source.with_name('code-verification-summary.json')
    out=analyze(json.loads(source.read_bytes()))
    payload=(json.dumps(out,sort_keys=True,allow_nan=False,indent=2)+'\n').encode()
    if '--check'in sys.argv:assert path.read_bytes()==payload
    else:path.write_bytes(payload)
    for a,c in out['totals'].items():print(a,*[c[k]for k in ('n','behavior','success','assistant','tools','checks','elapsed_s','post_patch','input','cached','output','reasoning')])
    for pair,c in out['pairs'].items():print(pair,c['screen'],c['assistant']['change'],c['assistant']['interval'],c['elapsed_s']['change'],c['elapsed_s']['interval'])
