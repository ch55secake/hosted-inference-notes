"""Equal-weight review ensembles from actual answers; only their launches are simulated."""
from itertools import permutations, product
import json
from random import Random
from statistics import mean, median

from votes import HERE, score, votes

DATA = json.loads((HERE/'votes.json').read_text())
SOURCE = {r['pr']:r['reviews']['sonnet-low']
          for r in map(json.loads,(HERE.parent/'canopy-next/reviews.jsonl').read_text().splitlines())}


def merge(legs, radius):
    # Keep a finding unless an earlier *review* already supplied a nearby one.
    # Never use panel judgements, matched issue IDs or cross-run text.
    out = []
    for _,_,notes in legs:
        keep = [n for n in notes if not any(n[0]==p[0] and abs(n[1]-p[1])<=radius for p in out)]
        out.extend(keep)
    return out


def launch(pr, ids, legs, wait, slots, miss, cache=True):
    # Logs contain any paid retries. Adjust only the first input price for
    # each identical-prefix Sonnet call; leave all retry and output fees in.
    spend = 0
    free = [0]*slots
    ends = []
    gate = 0
    for j,(i,(seconds,cost,_)) in enumerate(zip(ids,legs)):
        start = min(free)
        if wait and j==2:
            start = max(ends)
        if cache and len(ids)>1 and all(m<3 for m in ids):
            n,_,_,_,duration,event,*_ = SOURCE[pr][i]
            assert abs(duration-seconds)<.001 and n>=512
            if j==0:
                gate = event or seconds
                cost += (.5*n)/1e6
            else:
                start = max(start,gate)
                cost += ((.1+2.4*miss-2)*n)/1e6
        spend += cost
        end = start+seconds
        free[free.index(min(free))] = end
        ends.append(end)
    return spend,max(ends)


def rows(pr, recipe, radius):
    d = DATA[pr]
    if recipe in ('pair','three','ballot','early'):
        k = 2 if recipe=='pair' else 3
        pool = d['runs']['Sl']
        assignments = permutations(range(3),k)
    elif recipe.startswith('Sl+'):
        pool = d['runs']['Sl']+d['runs'][recipe[3:]]
        assignments = product(range(3),range(3,6))
    else:
        pool = d['runs'][recipe]
        assignments = [[i] for i in range(3)]
    for ids in assignments:
        legs = [pool[i] for i in ids]
        skip = False
        if recipe in ('ballot','early'):
            notes,done = votes(legs,radius)
            if recipe=='early' and done:
                skip = True
                ids,legs = ids[:2],legs[:2]
        else:
            notes = merge(legs,radius)
        def sched(slots=3,miss=.05,cache=True):
            return launch(pr,ids,legs,recipe=='early',slots,miss,cache)
        usd,latency = sched()
        uncached,instant = sched(cache=False)
        yield (d['n'],*score(notes,d['n']),usd,uncached,sched(miss=0)[0],sched(miss=.2)[0],
               int(skip),len(ids),latency,sched(2)[1],sched(1)[1],instant)


def metrics(s):
    gold,hit,fp,complete,clean,notes,usd,raw,perfect,stress,skip,calls = s
    return dict(recall=hit/gold,precision=hit/(hit+fp) if hit+fp else 0,
                f2=5*hit/(4*gold+hit+fp),complete=complete,clean=clean,fp=fp,hits=hit,notes=notes,
                cost=usd,uncached=raw,perfect=perfect,miss20=stress,skips=skip,calls=calls,
                per_complete=usd/complete if complete else None,per_hit=usd/hit if hit else None)


def compare(prs):
    names = [('Sl',0),('Sd',0),('Sx',0),('Ol',0),('Ll',0),('Hl',0),('ballot',10),('early',10)]
    for recipe in ('pair','three','Sl+Ll','Sl+Gl','Sl+Ol','Sl+Al','Sl+Hl'):
        names.extend((recipe,r) for r in (1,5,10,25,50))
    out = {}
    for recipe,r in names:
        key = recipe+('-'+str(r) if r else '')
        pr_data = [list(rows(pr,recipe,r)) for pr in prs]
        means = [list(map(mean,zip(*data)))[:12] for data in pr_data]
        m = metrics(list(map(sum,zip(*means))))
        for idx,name in enumerate(('p50','two_slots','serial','no_gate'),12):
            m[name] = median(a[idx] for data in pr_data for a in data)
        out[key] = m
        if key=='Sl':
            base = means
        elif key in ('Sd','Sx','pair-10','three-10','Sl+Ll-10','Sl+Ol-10','early-10'):
            rng = Random(20261225)
            deltas = []
            for _ in range(3000):
                ix = rng.choices(range(len(means)),k=len(means))
                x,y = (metrics(list(map(sum,zip(*(t[i] for i in ix))))) for t in (means,base))
                deltas.append([x[j]-y[j] for j in ('recall','precision','f2','complete','fp','cost')])
            m['vs_Sl'] = {k:[sorted(z)[75],sorted(z)[2924]]
                          for k,z in zip(('recall','precision','f2','complete','fp','cost'),zip(*deltas))}
    assert out['early-10']['f2']==out['ballot-10']['f2']
    assert out['early-10']['cost']<=out['ballot-10']['cost']
    return out


if __name__=='__main__':
    assert set(DATA)==set(SOURCE)
    assert all(len({x[0] for x in v})==1 for v in SOURCE.values())
    test = [k for k in DATA if not k.startswith(('cal.com','discourse'))]
    train = sorted(DATA.keys()-set(test))
    assert (len(train),len(test))==(20,30)
    out = {'test':compare(test),'other':compare(train),'all':compare(list(DATA))}
    ref = json.loads((HERE/'panels.json').read_text())
    for subset in ('all','test'):
        for k,r in [('Sl','Sl'),('Sx','Sx'),('ballot-10','SlSlSl-10')]:
            m = out[subset][k]
            assert abs(m['f2']-ref[subset][r]['f2'])<1e-8
            assert abs(m['uncached']-ref[subset][r]['usd'])<1e-8
    for k,v in out['test'].items():
        if not '-' in k or k.endswith('-10'):
            print(k,*(round(v[h],3) for h in ('recall','precision','f2','fp','complete','clean',
                'cost','per_complete','p50','two_slots','serial','no_gate')))
    (HERE/'breadth.json').write_text(json.dumps(out,indent=2)+'\n')
