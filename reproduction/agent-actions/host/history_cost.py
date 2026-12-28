"""Longer generated local-only profiles, with identical tiny prompts and tool panels."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'grouping')]
from early import Instrument,run,SEED,summary,tokenizer

class Long(Instrument):
    def make(self,config,work,profile):
        config['agents']['build']['steps']=125
        super().make(config,work,profile)
def timeline(count,path):
    data=SEED|{'pattern.txt':''.join('sample_%04d = %d + 1\n'%(j,j) for j in range(960))}
    script=[[('read',dict(path='pattern.txt',limit=24,offset=1+(i*7+3+j*41)%900))for j in range(2)]for i in range(120)]
    o=Long(count,path)
    req,events,w=run(script,extension=False,custom=o.make,files=data,observe=o)
    assert len(req)==121 and w==data and len(events)==240 and all(t['state']['status']=='completed'for t in events)
    assert len(o.predicted)==120
    take=lambda key:[p for p in o.probes if p['type']==key]
    a,m,h=map(take,['context','model.request','http.request'])
    assert len(a)==len(m)==len(h)==121 and len(o.events)==121 and not take('problem')
    assert all(v['number']==i+1 for i,v in enumerate(a))
    assert len([r for r in req[-1]['messages']if r['role']=='tool'])==240
    rows=[]
    for i,d in enumerate(a[1:],1):
        exact=d.get('estimate')==o.predicted[i-1]
        rows.append(dict(expected=True,exact=exact,withheld=False,
           model=exact and m[i]['ready']==i and m[i]['contexts']==i+1,
           http=exact and h[i]['ready']==i and h[i]['contexts']==i+1,
           server=exact and o.events[i]==i,
           fetch_us=round(d['context']*1000),count_us=round(d['count']*1000),
           elapsed_us=round(d['ms']*1000)))
    return rows,sum(r['results'] for r in o.predicted)
def suite(count,path):
    runs=[timeline(count,path)for _ in range(3)]
    out={'per_profile_results':[n for rows,n in runs]}
    for a,b in [(0,120),(0,8),(8,32),(32,96),(96,120)]:
        out[f'{a+1}_{b}']=summary([r for seq,_ in runs for r in seq[a:b]])
    return out
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    path=Path(sys.argv[1])
    print(json.dumps(suite(tokenizer(path),path),indent=2,sort_keys=True))
