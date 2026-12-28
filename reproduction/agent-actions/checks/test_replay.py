from pathlib import Path
import sys,json,random
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay import reductions,replay
def test():
    rng=random.Random(621)
    for _ in range(12000):
        start=10
        s=rng.randrange(11,100)
        e=s+rng.randrange(0,35)
        ts=[]
        for j in range(rng.randrange(0,8)):
            a=rng.randrange(start,s+1);b=rng.randrange(a,s+1)
            ts.append([a,b,rng.randrange(b,e+1)])
        chosen={j for j in range(len(ts))if rng.randrange(2)}
        latest='actual'
        def simulate(kind):
            # Explicitly step the time axis until the stream and every call finish.
            for tick in range(s,e+1):
                left=0
                for j,(a,b,c)in enumerate(ts):
                    if j not in chosen or kind==latest:left+=int(tick<c)
                    elif kind=='early':left+=int(tick-start<c-b)
                if not left:return tick
            raise AssertionError()
        normal=simulate(latest)
        assert reductions([start,start,s,e],ts,chosen)==(normal-simulate('removed'),normal-simulate('early'))
    sibling=dict(time=[3,7,17])
    def rec(i,*,run=True,x=1,y=1,code=0,bg=False,dupe=False,ok=True,display=1):
        a=i*20
        one=dict(key=1,check=True,time=[a+2,a+5,a+18],exit=code,completed=ok,background=bg,display=display)
        return dict(time=[a+1,a+2,a+7,a+20],before=x,after=y,
            tools=[one]+([one]if dupe else[]))
    valid=[rec(0),rec(1)]
    assert replay(valid)['same_reply']['upper_ms']==11
    assert replay([rec(0),rec(1,display=2)])['same_reply']['calls']==0
    for change in [dict(bg=True),dict(code=None),dict(code=1),dict(x=2),dict(y=2),dict(dupe=True),dict(ok=False)]:
        assert replay([rec(0,**change),rec(1)])['primary']['calls']==0
    for change in [dict(bg=True),dict(code=1),dict(dupe=True),dict(ok=False)]:
        assert replay([rec(0),rec(1,**change),rec(2)])['primary']['calls']==int(change!=dict(ok=False))*(1+int('dupe'in change))
    assert replay([rec(0),dict(switched=True),rec(1)])['primary']['calls']==0
    assert replay([rec(0),rec(0)])['primary']['calls']==0
    v=rec(1)
    v['tools'].append(dict(time=[21,25,39]))
    assert replay([rec(0),v])['primary']['upper_ms']==0
    # A same-key hit before an intervening different version remains visible
    # in the per-version comparison, but not the unversioned previous result.
    v=replay([rec(0),rec(1,x=2,y=2,code=1),rec(2)])
    assert v['primary']['calls']==1 and v['args']['changed_exit']==2
    return dict(schedules=12000,sequence_checks=True)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(test(),sort_keys=True))
