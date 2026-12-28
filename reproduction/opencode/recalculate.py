#!/usr/bin/env python3
"""Recalculate the main quantitative claims with Python 3.10+ and no dependencies."""
import csv, collections, itertools, json, math, random, statistics, sys
from pathlib import Path
D=Path(__file__).resolve().parent/'data'

def check(ok):
    if not ok:raise ValueError('inconsistent numerical supplement')

def read(name):
    with (D/(name+'.csv')).open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f))
    for r in rows:
        for k,s in r.items():
            if k in ['task','arm','language','project','method','hook_class','first_tool']:continue
            r[k]=None if not s else int(s) if s.isdecimal() else float(s)
    return rows

def rate(rows,key):
    n=sum(r['success'] for r in rows)
    return sum(r[key] for r in rows)/n if n else None

def contrast(pairs,key):
    a,b=map(lambda rows:rate(rows,key),zip(*pairs))
    if b is None or not a:return None,None
    return b-a,100*(b/a-1)

def possible(pairs,phase):
    # Condition on the other arms. Swap only when all original assignment constraints survive.
    for switches in itertools.product((0,1),repeat=len(pairs)):
        alloc=[(r[flip],r[1-flip]) for r,flip in zip(pairs,switches)]
        if phase=='transfer':
            slots={(x['language'],x['period'],y['period']) for x,y in alloc}
            if len(slots)==12:yield alloc
        else:
            positions=collections.Counter((a['language'],a['period']) for a,b in alloc)
            counts=collections.Counter(a['period'] for a,b in alloc)
            if (len(positions)==8 and set(positions.values())=={1,2} and
                    len(counts)==4 and set(counts.values())=={3}):yield alloc

def quant(a,q):
    a=sorted(a)
    if not a:return None
    f=(len(a)-1)*q
    i=math.floor(f)
    return a[i]+(f-i)*(a[math.ceil(f)]-a[i])

def experiment(phase):
    first = phase=='transfer'
    treatment='locations' if first else 'excerpts'
    key='elapsed_s' if first else 'steps'
    rows=read(phase)
    task=collections.defaultdict(dict)
    for r in rows:
        check(r['arm'] not in task[r['task']])
        task[r['task']][r['arm']]=r
        check(abs(r['elapsed_s']-r['session_s']-r['hint_s']-r['verify_s'])<2e-6)
        check(r['input']+r['cached']+r['write_cache']==r['context_total'])
        check(r['lookup_tool_events']==r['completed_lookup_only_decisions']+
              r['lookup_events_batched_with_other_work_or_errors']+r['additional_batched_lookups'])
    check(len(task)==12 and len(rows)==(36 if first else 48))
    pairs=[(task[t]['stock'],task[t][treatment]) for t in sorted(task)]
    by_language=collections.defaultdict(list)
    for a,b in pairs:by_language[a['language']].append((a,b))
    check(len(by_language)==2 and all(len(v)==6 for v in by_language.values()))
    if first:
        for v in by_language.values():
            check(len({(a['period'],b['period']) for a,b in v})==6)
    else:
        for v in by_language.values():
            check(len({tuple(sorted((a['period'],b['period']))) for a,b in v})==6)
    print('\n'+phase)
    print('method,passes,seconds/pass,cold seconds/pass,steps,tools,lookup decisions,uncached input,cache reads,output,reasoning')
    for arm in sorted({r['arm'] for r in rows}):
        rs=[r for r in rows if r['arm']==arm]
        check(len(rs)==12)
        print(arm, sum(r['success'] for r in rs),rate(rs,'elapsed_s'),rate(rs,'cold_s'),
              *(sum(r[k] for r in rs) for k in ('steps','tools','completed_lookup_only_decisions','input','cached','output','reasoning')),sep=',')
        if not first:print('  passing both panels',sum(r['both'] for r in rs))
    observed,percent=contrast(pairs,key)
    check(observed is not None)
    scores=[contrast(a,key)[0] for a in possible(pairs,phase)]
    extreme=sum(x is None or abs(x)>=abs(observed)-1e-9 for x in scores)
    check(len(scores)==(64 if first else 96))
    print(treatment,'vs stock,',key,'/pass',observed,'percent change',percent)
    print('two-sided, extreme and total',extreme,len(scores),'p',extreme/len(scores))
    rng=random.Random(2026122746 if first else 2026122747)
    draws=collections.defaultdict(list)
    ks=sorted(set([key,'elapsed_s','steps']))
    for _ in range(20000):
        sample=[rng.choice(by_language[lang]) for lang in sorted(by_language) for j in range(6)]
        for k in ks:
            p=contrast(sample,k)[1]
            if p is not None:draws[k].append(p)
    for k in ks:
        p=draws[k]
        loo=[contrast(pairs[:i]+pairs[i+1:],k)[1] for i in range(len(pairs))]
        loo=[x for x in loo if x is not None]
        print(k,'change, percent',contrast(pairs,k)[1],'interval',quant(p,.025),quant(p,.975),
              'undefined',20000-len(p),'leave-one-out',min(loo),max(loo))
    if first:
        check(extreme==6 and abs(percent+20.93765623453141)<1e-8)
        print('without doublestar',contrast([p for p in pairs if p[0]['project']!='doublestar'],key)[1])
        check(all(a['decisions']-a['lookups']==b['decisions']-b['lookups'] for a,b in
                  [tuple(dict(decisions=x['steps'],lookups=x['completed_lookup_only_decisions']) for x in pair)
                   for pair in pairs]))

def coverage(name):
    table=collections.defaultdict(dict)
    for r in read(name):
        check(r['case'] not in table[r['method']])
        table[r['method']][r['case']]=r
        check((r['target_rows']>0)==bool(r['hit']) and
              (r['total_targets']==r['target_rows'])==bool(r['complete']))
    a=table['single-8192'];b=table['ranges-8192']
    check(set(a)==set(b))
    win=sum(b[k]['hit']>a[k]['hit'] for k in a)
    lost=sum(b[k]['hit']<a[k]['hit'] for k in a)
    n=win+lost
    exact=min(1,2*sum(math.comb(n,i) for i in range(min(win,lost)+1))/(2**n))
    print('\n'+name,len(a),'wins',win,'losses',lost,'p',exact)
    print('method,hits,complete,targets,rows,median tokens')
    for method,q in sorted(table.items()):
        check(set(a)==set(q))
        tokens=[x['tokens'] for x in q.values() if x['tokens'] is not None]
        print(method, *(sum(x[j] for x in q.values()) for j in ('hit','complete','target_rows','all_rows')),
              statistics.median(tokens) if tokens else '',sep=',')
    if name=='files-offline':
        check((win,lost)==(23,5))
        h=table['hook'];e=table['echo']
        check(all(e[k]['tokens']<=h[k]['tokens'] and e[k]['bytes']<=h[k]['bytes'] and
                  e[k]['target_rows']>=h[k]['target_rows'] and e[k]['all_rows']>=h[k]['all_rows'] for k in a))
        print('echo minus hook', {j:sum(e[k][j]-h[k][j] for k in h)
                                    for j in ['hit','complete','target_rows','all_rows','tokens']})
    else:check((win,lost)==(11,4))

def field():
    old=json.loads((D/'decisions.json').read_text())
    broad=json.loads((D/'syntax.json').read_text())
    print('\npublic session accounting')
    for model in ['sonnet_56','opus_56','astra_63']:
        for scope in ['retained','common_complete']:
            v=old[model][scope]
            n=v['native']
            check(n['qualifying_calls']-n['mixed_calls']-n['excess_parallel_calls']==n['linked_pure_groups'])
            b=broad[model][scope]['counts']
            denom=v['main']['main_decisions']
            check(denom==b['main_decisions'] and b['prior_opportunities']==v['recognized']['opportunities'])
            print(model,scope,'decisions',denom,'one per attempt, native, literal, broader, direct %',
                  *(round(100*x/denom,5) for x in (b['sessions'],n['opportunities'],b['prior_opportunities'],
                                                        b['opportunities'],b['direct_source_only'])))
def main():
    pilot=read('pilot')
    check(len(pilot)==24)
    print('Pilot selections')
    for arm in sorted({r['arm'] for r in pilot}):
        rs=[r for r in pilot if r['arm']==arm]
        print(arm,'pass',sum(r['success'] for r in rs),'seconds/pass',rate(rs,'elapsed_s'))
    experiment('transfer')
    coverage('files-offline')
    coverage('files-middle')
    if (D/'excerpts.csv').exists():experiment('excerpts')
    field()
if __name__=='__main__':main()
