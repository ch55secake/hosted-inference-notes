"""Reprice fixed-length conversations at different model boundaries. No API calls.

Input is the private size-only trace from relay/trace.py. One segment is one
independent conversation. Do not distribute the original trace with this file.
"""
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).parent
# 5-minute writes, cache hits, generation; USD per million.
RATES = {'F': (10, .20, 40), 'O': (5, .20, 20), 'S': (2.5, .10, 10),
         'H': (.125, .01, .5), 'L': (.625, .05, 2.5)}
# F=Fable 5.2, O=Opus 5.6, S=Sonnet 5.6, H=Haiku 5.5. L is Haiku >100k.
READS = {'F': 'HF', 'O': 'HFOS', 'S': 'HS', 'H': 'H'}


def routes(g):
    n = len(g)
    first = next((i for i, x in enumerate(g) if x['patch']), n)
    after = min(n, first + 1)
    for name in READS:
        yield name, name * n
    for a, b in ('FO', 'HO', 'SO', 'HF', 'HS'):
        for label, i in [('1', 1), ('3', 3), ('8', 8), ('edit', after)]:
            yield a + b + '-' + label, a * min(n, i) + b * max(0, n-i)
    # The first 3 are cheap. Fable then runs up to and including its first
    # patch. Opus reads blocks from *both* earlier models.
    cut = min(n, 3)
    stop = next((i+1 for i in range(cut, n) if g[i]['patch']), n)
    yield 'HFO', 'H'*cut + 'F'*(stop-cut) + 'O'*(n-stop)
    # Once the first patch is complete, wait for an actual cache expiry.
    cold = next((i for i in range(after,n)
                 if g[i-1]['ms']/1000 + g[i]['gap'] >= 300), n)
    yield 'FO-expiry', 'F'*cold + 'O'*(n-cold)


def price(g, route, scale=1, miss=0, observed=False, extra=0):
    assert len(g) == len(route)
    total = generation = reads = writes = switch = 0
    seen = set()
    changes = distance = prior = 0
    for i, (m, x) in enumerate(zip(route, g)):
        assert seen.issubset(READS[m]), (seen, m)
        seen.add(m)
        p = round(x['s'] * scale) + distance
        o = round(x['o'] * scale)
        w, h, out = RATES['L' if m=='H' and p>100000 else m]
        # Only previous *inputs* were cached at the last request. No
        # cross-model hits. No carryover between segments, even on day 1.
        eligible = 0
        if i and g[i-1]['ms']/1000 + x['gap'] < 300:
            eligible = min(p, prior)
            if observed:
                eligible = min(eligible, round(x['r']*scale) + prior-round(g[i-1]['s']*scale))
            if eligible < 512:
                eligible = 0
        hit = (1-miss)*eligible
        if i and route[i-1] != m:
            switch += hit*(w-h)
            hit = 0
            changes += 1
            o += extra
            distance += extra
        writes += (p-hit)*w
        reads += hit*h
        generation += out*o
        prior = p
    total = writes+reads+generation
    return [total/1e6, writes/1e6, reads/1e6, generation/1e6,
            switch/1e6, changes]


def analyze(sample, **kwargs):
    logs = {}
    for g in sample:
        for name, route in routes(g):
            logs.setdefault(name, []).append(price(g, route, **kwargs))
    table = {}
    for name, vals in logs.items():
        base = logs[name[0]]
        t = [round(sum(v), 5) for v in zip(*vals)]
        table[name] = dict(zip(('usd','write','read','out','switch_penalty','changes'), t))
        table[name].update(cheaper=sum(v[0] < b[0]-1e-8 for v, b in zip(vals,base)),
                           switched=sum(v[-1]>0 for v in vals),
                           median_vs_start=round(median(v[0]/b[0] for v,b in zip(vals,base)),5))
    return table


def main():
    data = json.loads(Path(sys.argv[1]).read_text())
    sample = [g for _,g,_ in data]
    assert sum(map(len, sample)) == 20121
    # A useful comparison against a random selection of whole conversations:
    # use Fable throughout with probability p and Opus otherwise, for matching
    # *expected dollars*. Also price at the same number of Fable output tokens.
    outputs = sum(x['o'] for g in sample for x in g)
    thinking = sum(x['reason'] for g in sample for x in g)
    scenarios = {'ideal': {}, 'miss5': {'miss':.05}, 'longer': {'scale':1.3},
                 'observed': {'observed':True}, 'extra': {'extra':1024}}
    result = {k:analyze(sample, **v) for k,v in scenarios.items()}
    for target in [k for k in result['ideal'] if k.startswith('FO-')]:
        fate = [next(r for name,r in routes(g) if name == target) for g in sample]
        keep = sum(x['o'] for g,route in zip(sample,fate) for x,m in zip(g,route) if m=='F')
        reason = [sum(x['reason'] for x,m in zip(g,route) if m=='F')
                  for g,route in zip(sample,fate)]
        passed = [v for v,r in zip(reason,fate) if 'O' in r]
        for table in result.values():
            hi, lo, mixed = (table[n]['usd'] for n in ('F','O',target))
            table[target]['allocation'] = dict(f_share=keep/outputs,
                f_thinking=sum(reason)/thinking, f_calls=sum(r.count('F') for r in fate),
                median_transferred=median(passed), without=sum(v==0 for v in passed),
                lottery_usd=lo + keep/outputs*(hi-lo), at_equal_usd=(mixed-lo)/(hi-lo))
    result['editing'] = analyze([g for g in sample if any(x['patch'] for x in g)])
    result['late'] = analyze([g for g in sample if g[0]['day']>=8])
    result['size'] = dict(segments=len(sample),editing=sum(any(x['patch'] for x in g) for g in sample),
                          late=sum(g[0]['day']>=8 for g in sample), calls=sum(map(len,sample)),
                          outputs=outputs, thinking=thinking)
    for key, row in result['ideal'].items():
        if key.startswith('FO-'):
            print(key, row['usd'], row['allocation'])
    (HERE/'ladder.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__ == '__main__':
    main()
