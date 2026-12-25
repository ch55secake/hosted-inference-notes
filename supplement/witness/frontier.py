"""Price an idealized second look, plus alternative views at the same size.

Work entirely from aggregate counts and per-question indicators. A complete
window is an evidence proxy, never a claim about a model's answer.
"""
import json
from pathlib import Path
import random

HERE=Path(__file__).resolve().parent


def intervals(rows,rand):
    # Paired cluster bootstrap: resample repositories, then pool questions.
    groups=[]
    for repo in sorted({r['repo'] for r in rows}):
        diffs=[max(a['first'][0],a['compact'][0])-a['overlap'][0]
               for r in rows if r['repo']==repo for a in [r['arms']]]
        groups.append((sum(diffs),len(diffs)))
    samples=[]
    for _ in range(5000):
        draw=rand.choices(groups,k=len(groups))
        samples.append(100*sum(x for x,_ in draw)/sum(y for _,y in draw))
    samples.sort()
    return [round(samples[j],2) for j in [125,4874]]


def comparisons(rows,rand):
    arms=[r['arms'] for r in rows]
    coverage={k:sum(a[k][0] for a in arms) for k in arms[0]}
    tokens={k:sum(a[k][1] for a in arms) for k in arms[0]}
    delta=[max(a['first'][0],a['compact'][0])-a['overlap'][0] for a in arms]
    coverage['different']=coverage['overlap']+sum(delta)
    tokens['different']=tokens['first']+tokens['compact']
    return dict(coverage=coverage,tokens=tokens,wins=delta.count(1),losses=delta.count(-1),
                ci_points=intervals(rows,rand),common=sum(r['common'] for r in rows))


def price(rows,generated,miss):
    # Assume no framing is shared. Inputs and outputs are priced at standard
    # short-context Astra rates. One 512-token wrapper per call. Each repeated
    # source prefix >=1024 is explicitly marked and down-rounded to 128 tokens.
    def request(n):
        return (8*(n+512)+40*generated)/1e6
    def both(i):
        a=rows[i]['arms']
        shared=rows[i]['common']
        s=shared//128*128 if shared>=1024 else 0
        if not a['second'][1]:
            return 0
        # Uncached second request. For s shared tokens upgrade the first
        # request to a write, and replace the second fresh read with a hit
        # or rewrite. An oracle pays the upgrade only for chosen requests.
        return request(a['second'][1])+s*(10-8+.4*(1-miss)+10*miss-8)/1e6
    def tax(i):
        n=rows[i]['common']
        return (n//128*128 if n>=1024 else 0)*2/1e6
    arms=[r['arms'] for r in rows]
    eligible=[i for i,a in enumerate(arms) if a['second'][1]]
    absent=[i for i in eligible if not arms[i]['first'][0]]
    gains=[i for i in absent if arms[i]['second'][0]]
    base=sum(request(a['first'][1]) for a in arms)
    before=sum(a['first'][0] for a in arms)
    after=before+len(gains)
    assert after==sum(a['overlap'][0] for a in arms)
    ceiling=base*(after/before-1)
    result={}
    for key,pick in [('all',eligible),('misses',absent),('gains',gains)]:
        extra=sum(map(both,pick))
        # For a decision taken after seeing the first answer, prepay the
        # write premium for all eligible questions, even when not escalated.
        late=extra+sum(tax(i) for i in eligible if i not in pick)
        # If we never mark a reusable prefix, neither the first-call
        # premium nor a second-call discount applies.
        no_cache=sum(request(arms[i]['second'][1]) for i in pick)
        result[key]=dict(calls=len(pick),ideal=extra,late=late,no_cache=no_cache)
    singles={k:sum(request(a[k][1]) for a in arms) for k in ['first','long','union','compact','runtime','matched']}
    return dict(complete_first=before,complete_pair=after,singles=singles,ceiling=ceiling,
                second=result,different=base+singles['compact'])


def run():
    data=json.loads((HERE/'narrow.json').read_text())
    summary=json.loads((HERE/'summary.json').read_text())
    rng=random.Random(26)
    out={}
    for k in (4,8,16,32,64):
        rows=[r for r in data if r['k']==k]
        assert len(rows)==110 and len({r['index'] for r in rows})==110
        outcome=comparisons(rows,rng)
        outcome['best_of_15']=max(v['pair'] for key,v in summary.items() if int(key.split('-')[1])==k)
        outcome['prices']={f'{n}-{miss}':price(rows,n,miss)
                           for n in (256,1024,4096) for miss in (0,.05,.25)}
        out[k]=outcome
        print(k,outcome['coverage'],outcome['ci_points'])
    (HERE/'frontier.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    run()
