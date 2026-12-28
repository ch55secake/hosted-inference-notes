"""Attribution of overlapping client clock intervals. Neither commands nor text are needed."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from math import ceil
from statistics import median

TAGS=('read','grep','glob','patch','shell','other')
@dataclass(frozen=True,slots=True)
class Tool:
    tag:str
    ok:bool
    a:int|None
    b:int|None
    c:int|None
    def fits(self,ticks):
        t,f,s,e=ticks
        return (all(type(k)is int for k in (self.a,self.b,self.c))
                and t<=self.a<=self.b<=min(self.c,s) and self.c<=e)
def tool(item):
    info=item.get('time')or{}
    return Tool(item['name']if item.get('name')in TAGS else 'other',
                (item.get('state')or{}).get('status')=='completed',
                info.get('created'),info.get('ran'),info.get('completed'))
def readclock(message):
    info=message.get('time')or{}
    v=tuple(info.get(k)for k in ('created','firstToken','streamed','completed'))
    return v if all(type(k)is int and k>0 for k in v) and list(v)==sorted(v) else None
def phase(q):
    x=q.b-q.a;y=q.c-q.b
    out=Counter(n=1,input_ms=x,called_ms=y,combined_ms=x+y,
                nonzero_input=x>0,nonzero_called=y>0,mostly_input=x>y)
    for threshold in (1000,10000):
        out[f'combined_gt_{threshold}']=int(x+y>threshold)
        out[f'called_gt_{threshold}']=int(y>threshold)
        out[f'discordant_{threshold}']=int(x+y>threshold>=y)
    return out

def bound(ticks,items,checks=()):
    t,f,s,e=ticks
    d=max(q.c-q.b for q in items)
    a=min(q.a for q in items);b=min(q.b for q in items)
    w=max(s,max(q.c for q in items))
    tail=w-s
    overlap=d-tail
    first=w-max(s,b+d)
    input_first=w-max(s,a+d)
    predicted=w-max(s,t+d)
    assert 0<=first<=input_first<=predicted<=tail<=d and first<=s-b
    out=Counter(n=1,tools=len(items),message_ms=e-t,stream_ms=s-t,
        tail_ms=tail,residual_ms=e-w,positive_wait=tail>0,service_max_ms=d,overlap_ms=overlap,
        first_ms=first,first_positive=first>0,first_gt_1s=first>1000,first_gt_100ms=first>100,
        window_ms=s-b,window_100ms=(s-b<=100),window_1s=(s-b<=1000),
        input_first_ms=input_first,all_at_start_ms=predicted,
        calls_same_ms=len({q.b for q in items})==1)
    if checks:
        finish=max(t+q.c-q.b if j in checks else q.c for j,q in enumerate(items))
        saved=w-max(s,finish)
        assert 0<=saved<=predicted
        out.update(checks=len(checks),check_ms=saved,check_positive=saved>0,check_gt_1s=saved>1000)
    return out
def percent(xs):
    z=sorted(xs)
    return dict(p50=median(z),p90=z[ceil(.90*len(z))-1],p95=z[ceil(.95*len(z))-1],p99=z[ceil(.99*len(z))-1])
class Census:
    def __init__(self):
        self.flow=Counter()
        self.tags=defaultdict(Counter)
        self.parts=defaultdict(Counter)
        self.batch=defaultdict(Counter)
        self.points=defaultdict(lambda:defaultdict(list))
    def add(self,ticks,items,after=False,checks=(),repeat=False):
        c=self.flow;c.update(decisions=1,tool_events=len(items),with_tools=bool(items))
        if ticks:
            t,f,s,e=ticks
            c.update(timed=1,total_ms=e-t,post_ms=e-s,bounded=(e-t<=60000),
                     bounded_ms=(e-t if e-t<=60000 else 0))
        else:c['untimed']+=1
        if not items:return
        groups=['all','short'] if ticks and ticks[-1]-ticks[0]<=60000 else ['all']
        complete=True
        for q in items:
            tag=self.tags[q.tag];tag['events']+=1
            if not q.ok:reason='not_completed'
            elif not ticks:reason='missing_message'
            elif not q.fits(ticks):reason='invalid_part'
            else:reason='accepted'
            tag[reason]+=1
            c[reason]+=1
            if reason!='accepted':
                complete=False;continue
            values=phase(q)
            for key in groups:
                k=key+'_'+q.tag
                self.parts[k].update(values)
                for name in ['input_ms','called_ms','combined_ms']:
                    self.points['tool_'+k][name].append(values[name])
        if not complete:
            c['incomplete_batch']+=1;return
        labels=['any']
        if len(items)>1:
            labels.append('multi')
            kinds={q.tag for q in items}
            if kinds<={'read','glob','grep'}:labels.append('lookups')
            if 'shell'in kinds:labels.append('multi_shell')
        else:labels.append('single')
        if after:
            labels.append('after')
            if checks:
                labels.append('after_check')
                if len(checks)==1 and all(i in checks or q.tag in ('read','grep','glob')for i,q in enumerate(items)):
                    labels.append('after_simple')
                if repeat:labels.append('after_repeat')
        z=bound(ticks,items,checks if after else ())
        for key in groups:
            for g in labels:
                u=key+'_'+g
                if g.startswith('after_'):
                    self.batch[u].update(z)
                else:
                    self.batch[u].update({k:v for k,v in z.items()if not k.startswith('check')})
                for name in ('window_ms','first_ms','tail_ms','overlap_ms','input_first_ms','all_at_start_ms'):
                    self.points['batch_'+u][name].append(z[name])
                if g.startswith('after_'):self.points['batch_'+u]['check_ms'].append(z['check_ms'])
    def report(self):
        q={k:{f:percent(v)for f,v in x.items()}for k,x in self.points.items()}
        return dict(flow=self.flow,tools=self.tags,phases=self.parts,batches=self.batch,quantiles=q)
