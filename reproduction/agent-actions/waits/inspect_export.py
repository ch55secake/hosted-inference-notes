"""Passive waiting-time diagnostic for durable OpenCode v2 message clocks.

Read one export through stdin. Never open any path from the document or
replay an action. Only aggregate numerical results leave the process.
"""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import json,math,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope import screen,WORD
from budget import invert,whole,need

LIMIT=128*1024*1024
MODES=('all_tools','shell','watch_word','direct_interval')
CAPS=(1000,3000,5000,10000,15000,30000,45000,60000,90000,120000,180000,240000,300000,600000)
def times(item,fields):
    data=item.get('time')
    if not isinstance(data,dict):return
    stamps=[data.get(key)for key in fields]
    if all(whole(t)and t>0 for t in stamps)and sorted(stamps)==stamps:return stamps
def selection(action):
    name=action.get('name')
    state=action.get('state')
    need(type(name)is str and type(state)is dict)
    if name!='shell':return False,False,None
    args=state.get('input')
    if type(args)is not dict or type(args.get('command'))is not str:return True,False,None
    command=args['command']
    meta=state.get('metadata')
    window=screen(command)
    interval=None
    if (window and not window.pipeline and (args.get('background')is None or args.get('background')is False)
        and type(meta)is dict and meta.get('status')=='completed' and type(meta.get('exit'))is int):
        interval=1000*window.seconds
    return True,WORD.search(command)is not None,interval

class Clock:
    def __init__(self):
        self.total=Counter()
        self.hist={k:Counter()for k in MODES}
        self.parts={k:Counter()for k in MODES}
    def add(self,message,actions):
        v=times(message,('created','firstToken','streamed','completed'))
        self.total.update(decisions=1,actions=len(actions))
        if not v:return
        start,first,stream,done=v
        self.total.update(timed=1,duration_ms=done-start)
        rows=[]
        for action in actions:
            stamp=times(action,('created','ran','completed'))
            shell,watch,interval=selection(action)
            if (not stamp or action['state'].get('status')!='completed'
                or not start<=stamp[0]<=stamp[1]<=stream or stamp[2]>done):
                self.total.update(incomplete=1,omitted_ms=done-start)
                return
            _,b,c=stamp
            if shell:
                args=action['state'].get('input')
                if type(args)is not dict or type(args.get('command'))is not str:
                    self.total['no_shell_text']+=1
            width=c-b
            rows.append((c, (width, width if shell else None, width if watch else None, interval)))
        peak=max([stream,*[c for c,_ in rows]])
        for j,key in enumerate(MODES):
            later=stream;selected=budget=0
            for c,ws in rows:
                delay=ws[j]
                if delay is not None:
                    selected+=1
                    delta=min(delay,ws[0])
                    budget+=delta
                    c-=delta
                if c>later:later=c
            if not selected:continue
            gain=peak-later
            self.hist[key][gain]+=1
            self.parts[key].update(calls=selected,batches=1,positive=int(gain>0),budget_ms=budget,maximum_ms=gain)
    def summary(self):
        clock=self.total['duration_ms'];need(clock>0)
        out={key:self.total[key]for key in ('decisions','timed','duration_ms','actions','incomplete','omitted_ms','no_shell_text')}
        out['scenarios']={}
        for name,h in self.hist.items():
            q=self.parts[name]
            v={k:q[k] for k in ('calls','batches','positive','budget_ms','maximum_ms')}
            v['gain_by_cap_ms']={str(n):sum(min(n,a)*b for a,b in h.items())for n in CAPS}
            v['maximum_fraction']=round(v['maximum_ms']/clock,8)
            # Invert independently by integer binary search. A null value means
            # even the full budget cannot reach one tenth of the decision clock.
            a,b=0,max(h,default=0)
            if v['maximum_ms']*10>=clock:
                while b-a>1:
                    mid=(a+b)//2
                    if 10*sum(min(mid,t)*k for t,k in h.items())>=clock:b=mid
                    else:a=mid
                v['minimum_integer_ms']=b
                need(b==math.ceil(invert(h,Fraction(clock,10))))
            else:v['minimum_integer_ms']=None
            out['scenarios'][name]=v
        return out

def strict(pairs):
    d={}
    for k,v in pairs:need(k not in d);d[k]=v
    return d

def load(data):
    need(0<len(data)<=LIMIT)
    doc=json.loads(data.decode('utf-8'),object_pairs_hook=strict,parse_constant=lambda _:need(False))
    need(type(doc)is dict and type(doc.get('info'))is dict and type(doc.get('messages'))is list)
    seen=set();counts=Clock()
    for m in doc['messages']:
        need(type(m)is dict and type(m.get('type'))is str)
        if m['type']!='assistant':continue
        key=m['id']
        need(type(key)is str and key and key not in seen)
        seen.add(key)
        parts=m.get('content')
        need(type(parts)is list and all(type(p)is dict and type(p.get('type'))is str for p in parts))
        counts.add(m,[p for p in parts if p['type']=='tool'])
    return counts.summary()

if __name__=='__main__':
    try:
        need(len(sys.argv)==1 and __debug__)
        report=load(sys.stdin.buffer.read(LIMIT+1))
        print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))
    except (Exception,KeyboardInterrupt):
        print('No report. Supply one supported UTF-8 export with durable clocks on stdin.',file=sys.stderr)
        raise SystemExit(2)
