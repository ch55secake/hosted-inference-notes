"""Artificial pairs, counter validation, tariff comparisons and schedule checks."""
import json,sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from numeric import replay,parse

def run():
    stream=(D/'example.jsonl').read_bytes().splitlines()
    a=replay(stream)
    values=a['public-alert']
    assert values['sonnet_56']['totals']['scope']['scored']==3
    assert values['astra_63']['totals']['standard']['8192_tp']==1
    assert values['astra_63']['totals']['standard']['exact']==1
    assert 'astra_63' not in a['retention']
    clock=a['retention']['sonnet_56']['totals']['clock_wide']
    assert clock['point']==10000+10133+10276
    trial=a['change-field']['sonnet_56']
    d=trial['totals']['wide_confirm']
    assert d['switch']==1 and d['convert']==10276 and d['changed']==2
    assert d['writes']==20705 and d['difference20']==39*10276-15*20705==90189
    assert d['lo5']==d['hi5']==90189 and d['lo30']==-15*20705
    clone=json.loads(stream[0]);clone[1]=2;clone[2]=True
    pooled=replay([*stream,json.dumps(clone)])
    for group in ('public-alert','retention','change-field'):
        assert pooled[group]['sonnet_56']['totals']['scope']['tasks']==2
        assert pooled[group]['sonnet_56_common']==a[group]['sonnet_56']
    invalid=[[],["other",1,False,[]],["sonnet_56",False,False,[]]]
    for i,k,val in ((0,0,1),(0,0,-1),(0,1,True),(0,5,2),(0,8,0),(1,10,False),
                    (1,11,500000),(2,0,10),(2,1,1.1),(3,9,"no")):
        o=json.loads(stream[0]);o[3][i][k]=val
        invalid.append(o)
    for obj in invalid:
        try:parse(json.dumps(obj))
        except ValueError:pass
        else:raise AssertionError()
    return dict(families=2,checks=3,refusals=len(invalid))

if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    print(json.dumps(run(),sort_keys=True))
