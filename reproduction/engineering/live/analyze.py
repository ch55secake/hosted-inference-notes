"""Independent of OpenCode. Requires only an anonymous JSON experiment ledger and Python stdlib."""
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median
from random import Random
from math import comb
import json,itertools,sys
SEED=27122026551
SAMPLES=20000
ARMS=('stock','last','anchored')
RAW=('assistant','steps','tools','errors','read','grep','glob','edit','pure','investigation','edit_batches','completed_files','rereads','pre_rereads','decoded_rereads','overlap','tool_bytes','input','cached','write_cache','output','reasoning','context_total','elapsed_s','session_s','render_s','verify_s','success','verified','passed','total','timeout','size','long','signals','changed_files')
RATIO=('assistant','tools','elapsed_s','session_s','pure','rereads','pre_rereads','input','cached','context_total','output','reasoning','out_total','tool_bytes')
def rnd(v):return round(v,9) if isinstance(v,float) else v
def interval(v):
    if not v:return None
    v=sorted(v)
    return [rnd(v[int((len(v)-1)*q)])for q in (.025,.975)]
def sign(x):
    p=sum(v>0 for v in x);n=sum(v<0 for v in x)
    return dict(fewer=n,equal=len(x)-p-n,more=p,
        p=rnd(min(1,2*sum(comb(n+p,k)for k in range(min(p,n)+1))/2**(n+p))))
def fold(block):
    tab={k:rnd(sum(r[k]for r in block)) for k in RAW}
    tab['out_total']=tab['output']+tab['reasoning']
    tab['n']=len(block)
    tab['solved_rates']={k:rnd(tab[k]/tab['success']) if tab['success'] else None for k in RATIO}
    tab['first']=dict(Counter(r['first']for r in block))
    tab['first_tool']=dict(Counter(r['first_tool']for r in block))
    tab['medians']={k:median(r[k]for r in block)for k in ('assistant','tools','elapsed_s','input','peak_in','rereads')}
    tab['peak']=max(r['peak_in']for r in block)
    tab['episodes_reread']=sum(r['rereads']>0 for r in block)
    tab['episodes_pre_reread']=sum(r['pre_rereads']>0 for r in block)
    return tab
def compare(cases,a,b,reps):
    """All relative changes use a / b - 1, with success counted inside every sample."""
    x=[c[a] for c in cases];y=[c[b]for c in cases];n=len(x)
    ax=[r['success'] for r in x];ay=[r['success']for r in y]
    sa=sum(ax);sb=sum(ay)
    solves=[(sum(map(ax.__getitem__,ids)),sum(map(ay.__getitem__,ids)))for ids in reps]
    ret={'quality':dict(sign=sign([i-j for i,j in zip(ax,ay)]),
      gained=[i['label']for i,j in zip(x,y)if i['success']>j['success']],
      lost=[i['label']for i,j in zip(x,y)if i['success']<j['success']],
      rate=(sa-sb)/n,interval=interval([(i-j)/n for i,j in solves]))}
    for metric in RATIO:
        u=[r[metric]for r in x];v=[r[metric]for r in y]
        U=sum(u);V=sum(v)
        change=U*sb/(V*sa)-1 if V and sa and sb else None
        delta=U/sa-V/sb if sa and sb else None
        omit=[];draws=[]
        for i in range(n):
            if (V-v[i])>0 and sa>ax[i] and sb>ay[i]:
                omit.append((U-u[i])*(sb-ay[i])/((V-v[i])*(sa-ax[i]))-1)
        for ids,(p,q) in zip(reps,solves):
            if p*q==0:continue
            t=sum(map(v.__getitem__,ids))
            if t:draws.append(sum(map(u.__getitem__,ids))*q/(t*p)-1)
        dif=[p-q for p,q in zip(u,v)]
        both=[j for i,j in enumerate(dif) if ax[i] and ay[i]]
        ret[metric]=dict(delta=rnd(delta),relative=rnd(change),interval=interval(draws),valid=len(draws),
            omit=list(map(rnd,[min(omit),max(omit)]))if omit else None,
            sign=sign(dif),sign_both=sign(both),largest_decrease=rnd(min(dif)),largest_increase=rnd(max(dif)),
            cut=[x[i]['label']for i,d in enumerate(dif)if d<0],added=[x[i]['label']for i,d in enumerate(dif)if d>0])
    return ret
def analyze(raw,n=23,draws=SAMPLES):
    assert len(raw)==n*3
    rows=[dict(r,out_total=r['output']+r['reasoning'])for r in raw]
    cases=defaultdict(dict)
    for i,r in enumerate(rows):
        assert r['order']==i+1 and r['period']==1+i//n and r['arm'] in ARMS
        assert r['arm'] not in cases[r['label']]
        assert r['success']<=r['verified'] and 0<=r['passed']<=r['total']
        assert not r['success'] or (r['passed']==r['total'] and not r['timeout'])
        assert r['input']+r['cached']+r['write_cache']==r['context_total']
        assert r['assistant']>=r['steps']>=r['pure']>=r['investigation']
        assert r['completed_files']>=r['rereads']>=r['decoded_rereads']>=r['overlap']
        assert r['rereads']>=r['pre_rereads']
        assert r['tools']==r['read']+r['glob']+r['grep']+r['edit']
        assert abs(r['elapsed_s']-(r['session_s']+r['render_s']+r['verify_s']))<2e-6
        cases[r['label']][r['arm']]=r
    assert len(cases)==n and all(set(c)==set(ARMS)for c in cases.values())
    for case in cases.values():
        assert {r['period']for r in case.values()}=={1,2,3}
        assert len({(r['language'],r['long'],r['total']) for r in case.values()})==1
        assert all(r['size']<=case['stock']['size']for r in case.values())
    ordered=[cases[label]for label in sorted(cases)]
    rng=Random(SEED)
    reps=[rng.choices(range(n),k=n)for _ in range(draws)]
    report={'seed':SEED,'draws':draws,'totals':{a:fold([r for r in rows if r['arm']==a]) for a in ARMS}}
    for key in ('language','period'):
        report[key]={v:{a:fold([r for r in rows if r[key]==v and r['arm']==a])for a in ARMS}
                     for v in sorted({r[key]for r in rows})}
    report['comparisons']={a+'_vs_'+b:compare(ordered,a,b,reps)for a,b in (
         ('anchored','stock'),('last','stock'),('anchored','last'))}
    return report
def self_test():
    assert sign([-1,0,1])['p']==1 and sign([0,0])['p']==1 and sign([-1]*4)['p']==0.125
    def fake(a,b,c):return {**{k:a for k in RATIO},'label':c,'success':b}
    pairs=[{'A':fake(4,1,'one'),'B':fake(6,1,'one')},{'A':fake(3,0,'two'),'B':fake(4,1,'two')}]
    u=compare(pairs,'A','B',[[0,1],[1,1],[0,0]])
    assert u['assistant']['relative']==.4 and u['assistant']['valid']==2
    assert u['assistant']['delta']==2 and u['quality']['lost']==['two']
    assert u['assistant']['omit']==[-.333333333,-.333333333]
if __name__=='__main__':
    self_test()
    if '--test' in sys.argv:print('Ratio, denominator and sign controls passed.');sys.exit(0)
    parent=Path(__file__).resolve().parents[1]/'aggregate'
    source=Path(sys.argv[1]) if len(sys.argv)>1 else parent/'continuations.json'
    output=source.with_name('continuations-summary.json')
    result=analyze(json.loads(source.read_bytes()))
    b=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    if '--check' in sys.argv:assert b==output.read_bytes()
    else:output.write_bytes(b)
    for k,v in result['totals'].items():print(k,*[v[m]for m in ('success','assistant','tools','pure','input','cached','output','reasoning','elapsed_s')])
    for k,v in result['comparisons'].items():print(k,*[(m,v[m]['relative'],v[m]['interval'])for m in ('assistant','elapsed_s')])
