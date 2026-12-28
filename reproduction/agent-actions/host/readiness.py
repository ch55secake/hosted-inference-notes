"""Controlled local reception timing. Requires the same synthetic OpenCode lab as validate.py."""
import sys,os,time,json,random,statistics,math,shutil
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'grouping')]
from probe import run,SEED,pack,ensure
from forecast import tokenizer,cli

class Observation:
    def __init__(self,count,hook):
        self.count=count
        self.hook=hook
        self.received=[];self.ready=[];self.done=[];self.counters=[];self.steps=[]
        self.marks={}
    def arrival(self):
        self.received.append(time.monotonic_ns())
    def usage(self,body,i):
        # Fictional accounting fields only. This program speaks to no provider.
        x=dict(id='chatcmpl-study',object='chat.completion.chunk',model='solve',created=1,choices=[],
            usage=dict(prompt_tokens=10000+i*100,completion_tokens=40,total_tokens=10040+i*100,
                       prompt_tokens_details=dict(cached_tokens=2497),
                       completion_tokens_details=dict(reasoning_tokens=7)))
        end=b'data: [DONE]\n\n'
        assert body.endswith(end)
        return body[:-len(end)]+b'data: '+pack(x)+b'\n\n'+end
    def make(self,config,work,profile):
        if not self.hook:return
        dest=profile/'meter';dest.mkdir()
        shutil.copyfile(HERE/'signal.ts',dest/'server.ts')
        config['plugins']=[str(dest)]
    def watch(self,pipe,profile,captured):
        outer=self
        class Lines:
            def readline(self,size):
                data=pipe.readline(size)
                if data:
                    captured.append(data)
                    if b'"type":"step_finish"'in data:
                        outer.done.append(time.monotonic_ns())
                        t=json.loads(data)['part']['tokens']
                        outer.counters.append([t.get('input'),t.get('output'),t.get('reasoning'),(t.get('cache')or{}).get('read')])
                return data
        def emit(b):
            self.ready.append(time.monotonic_ns())
            self.steps.append((b['results'],b['increment']))
            if self.hook:(profile/('ready-'+str(len(self.ready)))).touch(exist_ok=False)
        self.stats=cli(Lines(),self.count,emit)
    def finish(self,profile):
        if self.hook:
            for line in (profile/'marks').read_text().splitlines():
                name,i,value=json.loads(line)
                self.marks.setdefault(name,[]).append((i,value))
    def measure(self):
        assert len(self.ready)==4 and len(self.received)==len(self.done)==5
        assert len(self.steps)==4 and all(r>0 for r,v in self.steps)
        for i,(p,v,r,c) in enumerate(self.counters):
            assert p==7503+i*100 and v==33 and r==7 and c==2497
        if self.hook:
            assert set(self.marks)=={'model.request','http.request'}
            for events in self.marks.values():
                assert [k for k,v in events]==list(range(5))
                assert events[0][1] is False
        return [dict(lead=(self.received[i+1]-self.ready[i])//1000,
                  finish_lead=(self.received[i+1]-self.done[i])//1000,
                  calculation=(self.ready[i]-self.done[i])//1000,
                  results=self.steps[i][0],
                  **{k:t[i+1][1]for k,t in self.marks.items()})for i in range(4)]

def one(count,hook,size,debug=False):
    data=SEED|{'pattern.txt':''.join('sample_%04d = %d + 1\n'%(j,j)for j in range(960))}
    n,limit={'large':(8,256),'medium':(4,64),'small':(2,2)}[size]
    rows=[[('read',dict(path='pattern.txt',limit=limit,offset=1+((j%3)*25+i*9)))for j in range(n)]for i in range(4)]
    o=Observation(count,hook)
    r,c,w=run(rows,extension=False,custom=o.make,files=data,observe=o)
    assert w==data and len(c)==4*n and len(r)==5
    if debug:
        print(json.dumps(dict(events=o.marks,counts=o.counters,steps=o.steps,ready=len(o.ready),
             received=len(o.received),done=len(o.done),tool_status=dict(Counter(q['state']['status']for q in c)))))
    return o.measure()

def summarize(records):
    def dist(xs):
        v=sorted(xs)
        return dict(min=v[0],median=statistics.median(v),p90=v[math.ceil(.9*len(v))-1],max=v[-1])
    out=dict(transitions=len(records),ready_before_server=sum(q['lead']>0 for q in records),
        over_10ms=sum(q['lead']>10000 for q in records),finish_before_server=sum(q['finish_lead']>0 for q in records))
    for key in ('lead','calculation','finish_lead','results'):out[key]=dist([q[key]for q in records])
    for k in ('model.request','http.request'):
        if k in records[0]:out[k]=sum(q[k]for q in records)
    return out
def trial(count):
    order=[(use,label) for label in ('small','medium','large') for use in ([False]*4+[True]*8)]
    random.Random(852261).shuffle(order)
    by={}
    for use,size in order:
        a=one(count,use,size)
        key='hook'if use else'plain'
        for tag in (key,key+'_'+size):by.setdefault(tag,[]).extend(a)
    return {k:summarize(rows)for k,rows in by.items()}

if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    count=tokenizer(sys.argv[1])
    if sys.argv[2:] == ['pilot']:
        print(one(count,True,'small',True))
    else:
        print(json.dumps(trial(count),sort_keys=True,indent=2))
