"""Offline audit of the forecasts and all 384 real SDK insertion probes."""
from collections import Counter
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import random
from statistics import mean,median
import sys

HERE = Path(__file__).resolve().parent
ARMS = ('before','after','compact')
N = 96
DRAWS = 10_000


def load(name):
    return json.loads((HERE/name).read_text())


def manifest():
    for row in (HERE/'frozen.sha256').read_text().splitlines():
        digest,filename = row.split()
        assert sha256((HERE/filename).read_bytes()).hexdigest() == digest,filename
    files = load('files.json')['files']
    assert len(files) == len({f['repo'].lower() for f in files}) == N
    assert len({f['key'] for f in files}) == N
    # Check that both addresses, their logged insertion results and offsets agree.
    base,patched = load('before.json'),load('after.json')
    last = {a['key']:a['last'] for a in load('display.json')}
    assert len(last) == N
    out = {}
    for rec,old,new in zip(files,base,patched,strict=True):
        key = rec['key']
        assert key == old['key'] == new['key']
        assert old['seam'] == new['seam'] and old['omitted']==new['omitted']
        assert sorted(t[3] for t in rec['targets'])==[0,1]
        for (_,_,line,side),a,b in zip(rec['targets'],old['addresses'],new['addresses'],strict=True):
            assert line==a['line']==b['line']==b['number']
            assert a['number']==line-side*old['omitted']
            assert a['landed']==(a['number']==line) and b['landed'] and b['content']
            assert 1 <= a['number'] <= last[key]
            assert a['number'] != old['seam']
        out[key]=dict(expected=[t[2] for t in rec['targets']],sides=[t[3] for t in rec['targets']],
                      before=old,after=new,last=last[key])
    return out


def parse(answer):
    try:
        pair=json.loads(answer)
    except (json.JSONDecodeError,ValueError):
        return None
    if not isinstance(pair,list) or len(pair)!=2 or not all(type(x) is int for x in pair):
        return None
    return pair


def translate(pair,sidecar):
    # Uses only the view metadata, never the question, expected answers or source grammar.
    if pair is None:
        return None
    seam,skip,last=sidecar
    def map_one(x):
        if not (0<x<=last) or x==seam:
            return 0
        return x+skip if x>seam else x
    return list(map(map_one,pair))


def quantify(values):
    return dict(total=sum(values),median=median(values),maximum=max(values),minimum=min(values))


def paired(a,b):
    # Positive numbers favor the first named arm. Entire files resampled together.
    ds=[int(x)-int(y) for x,y in zip(a,b,strict=True)]
    W,L=ds.count(1),ds.count(-1)
    rnd=random.Random(122596)
    stats=sorted(sum(rnd.choices(ds,k=len(ds))) for _ in range(DRAWS))
    n=W+L
    p=min(1,2*sum(comb(n,k) for k in range(min(W,L)+1))/(1<<n))
    return dict(wins=W,losses=L,ties=len(ds)-W-L,p_sign=p,
                change_pp=100*mean(ds),bootstrap95_pp=[100*stats[i]/len(ds) for i in (249,9749)])


def stats(records):
    meta=manifest()
    rows=[json.loads(line) for line in records.read_text().splitlines()]
    cells={(r['key'],r['mode']):r for r in rows}
    assert len(rows)==len(cells)==N*len(ARMS)
    actual={}
    for arm in ('before','after'):
        calls=[d[arm] for d in meta.values()]
        actual[arm]=dict(inserts=sum(a['landed'] for c in calls for a in c['addresses']),
                         content=sum(a['content'] for c in calls for a in c['addresses']),
                         omitted=quantify([c['omitted'] for c in calls]))
    metrics,complete={},{}
    for arm in (*ARMS,'translated'):
        observed='before' if arm=='translated' else arm
        requests=[cells[(k,observed)] for k in meta]
        c=Counter()
        hits=[]
        for item,req in zip(meta.values(),requests,strict=True):
            old=item['before']
            if observed in ('before','after'):
                assert req['view_hash']==item[observed]['view_hash']
            pair=parse(req['answer'])
            if arm=='translated':
                pair=translate(pair,(old['seam'],old['omitted'],item['last']))
            c['invalid_format']+=int(pair is None)
            hits.append(pair==item['expected'])
            if pair is None:
                continue
            for i,side in enumerate(item['sides']):
                actual_line=pair[i]
                success=actual_line==item['expected'][i]
                c['zeros']+=int(actual_line==0)
                c['head' if not side else 'tail']+=int(success)
                if side and not success:
                    c['tail_errors_matching_detached_label']+=int(actual_line==old['addresses'][i]['number'])
        complete[arm]=hits
        metrics[arm]=dict(pairs=sum(hits),**c,
                          length_stops=sum(r['stop']=='length' for r in requests),
                          input=quantify([r['input'] for r in requests]),
                          output=quantify([r['output'] for r in requests]),
                          elapsed_ms=quantify([r['ms'] for r in requests]))
    compares={}
    for a,b in (('after','before'),('compact','after'),('compact','before'),
                ('translated','before'),('after','translated')):
        compares[a+'-'+b]=paired(complete[a],complete[b])
    charge={}
    for a,b in (('after','before'),('compact','after'),('compact','before')):
        charge[a+'-'+b]={}
        for weight in (0,1,4,10):
            def cost(k,x):
                cell=cells[k,x]
                return cell['input']+weight*cell['output']
            ratios=[cost(k,a)-cost(k,b) for k in meta]
            charge[a+'-'+b][str(weight)]=dict(pct=100*sum(ratios)/sum(cost(k,b) for k in meta),
                fewer=sum(x<0 for x in ratios),equal=ratios.count(0),more=sum(x>0 for x in ratios))
    return dict(files=len(meta),model_calls=len(rows),sdk=actual,arms=metrics,
                paired_files=compares,input_plus_weighted_output=charge)


if __name__=='__main__':
    if '--sdk-only' in sys.argv:
        print(len(manifest()),'file pairs verified')
    else:
        print(json.dumps(stats(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'live.jsonl'),indent=2))
