"""Price threshold-aware covers, including the simple one-call recoding control.

The global counts are real. File and shard counts are estimates. A production
sender must count the final messages at the provider before selecting a plan.
"""
from itertools import combinations
import json
from math import ceil
from pathlib import Path
from statistics import mean

HERE = Path(__file__).parent
DATA = json.loads((HERE/'pack.json').read_text())
FIXED = 2048
TARGET = 2048


def split(weights,n):
    groups = [[] for _ in range(n)]
    for i in sorted(range(len(weights)),key=lambda i:-weights[i]):
        min(groups,key=lambda v:sum(weights[j] for j in v)).append(i)
    return groups


def planes():
    # Seven triples on seven groups, twelve triples on a 3×3 grid.
    yield 7, [tuple(sorted({i,(i+1)%7,(i+3)%7})) for i in range(7)]
    yield 9, ([(3*i,3*i+1,3*i+2) for i in range(3)] +
              [tuple(3*i+(a*i+b)%3 for i in range(3)) for a in range(3) for b in range(3)])


def designs(k):
    if k==1:
        for n in range(2,8):
            yield n,[(i,) for i in range(n)]
        return
    for n in range(k+1,9):
        yield n,list(combinations(range(n),k))
    if k==2:
        yield from planes()


def check(prompts,n,k):
    covered = {p for batch in prompts for p in combinations(sorted(batch),k)}
    assert covered == set(combinations(range(n),k))


def bill(plan,gen,miss,merge_tokens,amplify,retry):
    # Work in units of 1 short input token. Single request uses raw pricing.
    m = plan['requests']
    out = gen if m==1 else gen*amplify
    workers = plan['tier']*(plan['input'] + 5*m*out)
    workers -= plan['hits']*(.9 - 1.15*miss) - .25*plan['write']
    # Charge occasional whole-call repeats at raw price (no cache credit).
    workers += retry*plan['tier']*(plan['input']+5*m*out)
    # Integration over all answers. It, too, can cross a threshold.
    integrate = 0
    if m>1 and merge_tokens:
        t = 512+m*out
        integrate = (t + 5*merge_tokens)*(5 if t>100000 else 1)*(1+retry)
    return (workers+integrate)*.1/1e6


def single(n,encoding):
    return dict(kind=encoding,requests=1,input=n,hits=0,write=0,
                tier=5 if n>100000 else 1,peak=n,pairs=1.0)


def make(parts,weights,h,limit,k,mode,cache):
    for n,blocks in designs(k):
        if n>len(weights) or h>=limit:
            continue
        groups = split(weights,n)
        sizes = [sum(weights[i] for i in g) for g in groups]
        lengths = [h+sum(sizes[i] for i in b) for b in blocks]
        if max(lengths)>limit:
            continue
        assignments = [set(i for g in b for i in groups[g]) for b in blocks]
        if k>1:
            check(assignments,len(parts),k)
        pairs = {p for batch in assignments for p in combinations(sorted(batch),2)}
        # One real response per star writes its common prefix. Other members
        # of that star start after its first event. No cross-star hit credit.
        hits = write = 0
        if cache and k>1:
            left = list(blocks)
            while left:
                best = max(range(n),key=lambda i:(h+sizes[i])*(sum(i in b for b in left)-1))
                same = [b for b in left if best in b]
                if len(same)<2:
                    break
                prefix = h+sizes[best]
                hits += (len(same)-1)*prefix
                write += prefix
                left = [b for b in left if best not in b]
        elif cache and k==1:
            hits,write = h*(n-1),h
        yield dict(kind=f'{mode}-{n}x{len(blocks[0])}',requests=len(blocks),
                   input=sum(lengths),hits=hits,write=write,tier=1,peak=max(lengths),
                   pairs=len(pairs)/(len(parts)*(len(parts)-1)/2))


def run(row, *, limit=97000, miss=.05, merge_tokens=1024, amplify=1,
        cache=True, retry=.01, scale=1, style=2, fused=False):
    n,parts = row['input'],row['parts']
    ratio = (n-FIXED)/sum(v[0]+v[1] for v in parts)
    diff = [ceil(v[0]*ratio*scale) for v in parts]
    sizes = [ceil(v[style]*ratio*scale) for v in parts]
    singles = [single(n,'original')]
    sparse = FIXED+sum(diff)+sum(sizes)
    if sparse<=limit or sparse>100000:
        singles.append(single(sparse,'compact'))
    joint = [a+b for a,b in zip(sizes,diff)]
    if fused:
        joint = [min(j,ceil(v[4]*ratio*scale)) if v[4] else j for j,v in zip(joint,parts)]
        total = FIXED+sum(joint)
        if total<=limit or total>100000:
            singles.append(single(total,'fused'))
    menus = {'original':singles[:1],'compact':singles,
             'patch':[single(FIXED+sum(diff),'patch-only')|{'pairs':0.}]}
    for k,name in [(1,'disjoint'),(2,'pair'),(3,'triple')]:
        opts = singles.copy()
        opts.extend(make(parts,sizes,FIXED+sum(diff),limit,k,'diff',cache))
        opts.extend(make(parts,joint,FIXED,limit,k,'bundle',cache))
        menus[name] = opts
        if k==2:
            menus['triangle'] = [p for p in opts if p['requests'] in (1,3)]
    def cost(p,out):
        return bill(p,out,miss,merge_tokens,amplify,retry)
    results = {}
    for name,candidates in menus.items():
        p = min(candidates,key=lambda p:cost(p,TARGET))
        results[name] = p | dict(usd=mean(cost(p,g) for g in row['output']))
    return dict(pr=row['pr'],numbered=n,sparse=sparse,fused=FIXED+sum(joint),diff=FIXED+sum(diff),
                gen=round(mean(row['output'])),variants=results)


def scenario(recovery=0,**kwargs):
    rows = [run(r,**kwargs) for r in DATA['large']]
    small = DATA['small_usd']*(1+kwargs.get('retry',.01))
    tables = {}
    for m in rows[0]['variants']:
        policies = [r['variants'][m] for r in rows]
        # Full single-window redo if the merge cannot be trusted. Retain
        # worker, retry and merge fees regardless of that outcome.
        redos = sum(r['variants']['compact']['usd'] for r in rows if r['variants'][m]['requests']>1)
        costs = sum(p['usd'] for p in policies)+recovery*redos
        tables[m] = dict(large=costs,all=small+costs,workers=sum(p['requests'] for p in policies),
                         merges=sum(p['requests']>1 for p in policies),redo_all=redos,
                         pairs=mean(p['pairs'] for p in policies))
    return dict(rows=rows,totals=tables)


if __name__=='__main__':
    for k in [1,2,3]:
        for n,blocks in designs(k):
            check(blocks,n,k)
    variants = {'reference':{},'no_cache':{'cache':False},'double_output':{'amplify':2},
                'no_merge':{'merge_tokens':0},'miss20':{'miss':.2},'wide':{'scale':1.05},
                'narrow':{'scale':.95},'raw':{'style':3},'numbered':{'style':1},
                'strict':{'limit':90000},'at_limit':{'limit':100000},
                'fused':{'fused':True},'fused_wide':{'fused':True,'scale':1.05},
                'fused_narrow':{'fused':True,'scale':.95},
                'fused_nocache':{'fused':True,'cache':False},
                'fused_redo':{'fused':True,'recovery':.2},
                'fused_strict':{'fused':True,'limit':90000},
                'fused_double':{'fused':True,'amplify':2}}
    grid = {label:scenario(**args) for label,args in variants.items()}
    for r in grid['reference']['rows']:
        print(r['pr'],r['sparse'],[(m,p['kind'],round(p['usd'],4)) for m,p in r['variants'].items()])
    for label,v in grid.items():
        print(label,{m:round(s['all'],4) for m,s in v['totals'].items()})
    (HERE/'cover.json').write_text(json.dumps(grid,separators=(',',':'))+'\n')
