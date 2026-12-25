"""Re-score the four fact probes. No credentials, chat logs, or model required."""
import json
from pathlib import Path


HERE=Path(__file__).resolve().parent


def merge(a,b):
    """Treat disagreement as unknown. No hindsight selection using labels."""
    if a is None:
        return b
    if b is None or a==b:
        return a
    return None


def grade(key,answer):
    assert answer.keys()==key.keys()
    assert all(len(answer[k])==len(key[k])==3 for k in key)
    results={k:['unknown' if v is None else 'correct' if v==t else 'wrong'
                for t,v in zip(key[k],answer[k])] for k in key}
    return results


def summary(data):
    sets={'first':['first'],'disjoint':['disjoint'],'overlap':['overlap'],
          'first+disjoint':['first','disjoint'],'first+overlap':['first','overlap'],
          'union':['union'],'compact':['compact'],'probe':['probe'],
          'probe+read':['probe','read']}
    rows={}
    for name,workers in sets.items():
        trials=[data['runs'][w] for w in workers]
        answer=trials[-1]['answer']
        if len(trials)==2 and workers[-1]!='read':
            answer={k:list(map(merge,trials[0]['answer'][k],ans)) for k,ans in answer.items()}
        labels=grade(data['key'],answer)
        a=[v for detail in labels.values() for v in detail]
        usage=[sum(t) for t in zip(*(call for r in trials for call in r['tokens']))]
        f,c,o,r=usage
        elapsed=(sum(t['ms'] for t in trials) if name=='probe+read'
                 else max(t['ms'] for t in trials))
        rows[name]=dict(correct=a.count('correct'),wrong=a.count('wrong'),null=a.count('unknown'),
                        complete=sum(z==['correct']*3 for z in labels.values()),
                        ms=elapsed,usd=round((10*f+.4*c+40*(o+r))/1e6,6),usage=usage,labels=labels)
    return rows


if __name__=='__main__':
    out=summary(json.loads((HERE/'measurements.json').read_text()))
    for name,v in out.items():
        print(name,*[v[k] for k in ('correct','wrong','null','complete','ms','usd')])
    (HERE/'scores.json').write_text(json.dumps(out,indent=2)+'\n')
