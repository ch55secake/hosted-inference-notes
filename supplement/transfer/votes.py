"""IronBee: can we *prove* a third review cannot change a location ballot?

Uses only published reviews. Never use grades when selecting, clustering or
ordering a finding. The optional download keeps only numbers and public PR IDs.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
from io import TextIOWrapper
import json
from pathlib import Path
from statistics import mean, median
import sys
from urllib.request import urlopen

HERE = Path(__file__).parent
PIN = 'd7300e86b568dad527f501f50510ab5bdbff3bb5'
SOURCE = f'https://raw.githubusercontent.com/ironbee-ai/code-review-benchmarks/{PIN}/results/dataset/'
MODELS = {'claude-opus-5.5':'O','claude-sonnet-5.5':'S','claude-haiku-5.5':'H',
          'gpt-6-luna':'L','gpt-6.1-sol':'G','gemini-4-argon':'A'}
TIERS = {'low':'l','default':'d','xhigh':'x'}


def table(name):
    with urlopen(SOURCE+name+'.csv',timeout=90) as f:
        return [row for row in csv.DictReader(TextIOWrapper(f,encoding='utf8'))
                if row.get('model') in MODELS or name=='goldens']


def download():
    with ThreadPoolExecutor(4) as pool:
        runs, issues, matches, comments = pool.map(table,['runs','goldens','golden_results','findings'])
    gold = defaultdict(set)
    for v in issues:
        if v['in_core']=='True':
            gold[v['pr']].add(v['golden'])
    credits = defaultdict(list)
    for v in matches:
        if v['found']=='True' and v['golden'] in gold[v['pr']]:
            credits[v['matched_finding']].append(int(v['golden'].split('#g')[1]))
    paths = defaultdict(dict)
    notes = defaultdict(list)
    for v in comments:
        names = paths[v['pr']]
        f = names.setdefault(v['file'],len(names))
        line = int(v['line'] or '0')
        sev = {'low':1,'medium':2,'high':3,'critical':4}.get(v['model_severity'].lower(),0)
        notes[v['run']].append([f,line,sev,credits[v['finding']],int(v['panel']=='false_positive')])
    out = {pr:{'n':len(gold[pr]),'runs':{}} for pr in sorted(gold)}
    for v in runs:
        # Two Haiku xhigh parse errors stay in the single-model control.
        # They spent time and money and earned zero credit. No panel uses Hx.
        assert v['status']=='ok' or (v['status']=='parse_error' and not notes[v['run']])
        row = out[v['pr']]['runs']
        key = MODELS[v['model']]+TIERS[v['tier']]
        panel = row.setdefault(key,[])
        assert int(v['repeat'])==len(panel)+1
        panel.append([float(v['latency_s']),float(v['cost_uncached']),notes[v['run']]])
    assert len(out)==50 and sum(d['n'] for d in out.values())==158
    assert all(len(d['runs'])==18 and all(len(t)==3 for t in d['runs'].values()) for d in out.values())
    assert sum(len(x[3]) for k in notes.values() for x in k)==sum(map(len,credits.values()))
    (HERE/'votes.json').write_text(json.dumps(out,separators=(',',':'))+'\n')


def ballot(leg,width):
    result = {}
    for note in leg[2]:
        path,line,sev,_,_ = note
        slot = (path,(line-1)//width if width else 0)
        if slot not in result or result[slot][2]<sev:
            result[slot] = note
    return result


def votes(legs,width):
    a,b,c = [ballot(leg,width) for leg in legs]
    # Freeze representative priority by role, not by completion time.
    full = [a[k] if k in a else b[k] for k in sorted(a.keys()|b.keys())
            if (k in a)+(k in b)+(k in c)>=2]
    done = a.keys()==b.keys()
    if done:
        assert full==[a[k] for k in sorted(a)]
    else:
        assert a.keys()^b.keys()  # every such location can be swung by c
    return full, done


def score(notes,n):
    hits = len(set().union(*(r[3] for r in notes)))
    fp = sum(r[4] for r in notes)
    assert hits<=n
    return hits,fp,int(hits==n),int(hits==n and fp==0),len(notes)


def outcomes(records):
    # Each PR receives equal weight within one panel. No timing-dependent
    # selection. Latency is an offline maximum of logged response durations.
    m = len(records)
    scale = len({r[0] for r in records})/m
    gold,hit,fp,complete,clean,notes,usd,skip,saved,_,_ = [
        sum(x)*scale for x in zip(*(v[1:] for v in records))]
    return dict(gold=round(gold),hits=hit,fp=fp,recall=hit/gold,
                precision=hit/(hit+fp) if hit+fp else 0,
                f2=5*hit/(4*gold+hit+fp),complete=complete,clean=clean,notes=notes,
                usd=usd,skip=skip*1.0/(m*scale),saved=saved,skip_usd=usd-saved,
                p50=median(v[-2] for v in records),skip_p50=median(v[-1] for v in records),
                mean=mean(v[-2] for v in records),skip_mean=mean(v[-1] for v in records))


def compare(data):
    out = {}
    for model in sorted(next(iter(data.values()))['runs']):
        for level in [0,3]:
            rows = []
            for pr,d in data.items():
                for sec,cost,notes in d['runs'][model]:
                    selected = [v for v in notes if v[2]>=level]
                    rows.append((pr,d['n'],*score(selected,d['n']),cost,0,0,sec,sec))
            out[model+('-high' if level else '')] = outcomes(rows)
    panels = ['HlHlSl','LlLlSl','GlGlSl','SlSlOl','HlLlSl','HdLdSl',
              'SlHlLl','SlGlAl','SlSlSl','LlLlLl','HlHlHl','SlSlSx','SlSlOx']
    for key in panels:
        a,b,c = key[:2],key[2:4],key[4:]
        for width in (1,10,0):
            rows = []
            for pr,d in data.items():
                r = d['runs']
                for i,j,k in product(range(3),repeat=3):
                    if a==b and i==j or a==c and i==k or b==c and j==k:
                        continue
                    legs = r[a][i],r[b][j],r[c][k]
                    full,done = votes(legs,width)
                    cost = sum(l[1] for l in legs)
                    elapsed = max(l[0] for l in legs)
                    wait = max(legs[0][0],legs[1][0]) + (0 if done else legs[2][0])
                    rows.append((pr,d['n'],*score(full,d['n']),cost,int(done),
                                 legs[2][1] if done else 0,elapsed,wait))
            out[key+'-'+str(width)] = outcomes(rows)
    return out


if __name__=='__main__':
    if '--download' in sys.argv:
        download()
    data = json.loads((HERE/'votes.json').read_text())
    test = {pr:d for pr,d in data.items() if not pr.startswith(('cal.com','discourse'))}
    assert len(test)==30
    result = {'all':compare(data),'test':compare(test)}
    h = result['all']['Sl']
    assert round(h['hits']*3)==339 and round(h['fp']*3)==398
    print('panel   recall precision F2   all clean   $   %skip   $after   p50    new')
    for k,v in result['test'].items():
        if k.endswith('-1') or 'high' in k and k[:2] not in {'Sl','Hl','Ol'}:
            continue
        print(f'{k:10}',*(round(v[n],3) for n in ('recall','precision','f2','complete','clean',
                                                   'usd','skip','skip_usd','p50','skip_p50')))
    (HERE/'panels.json').write_text(json.dumps(result,indent=2)+'\n')
