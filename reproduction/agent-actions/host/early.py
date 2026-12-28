"""Check a synchronous in-client hook using a generated loopback provider only."""
import sys,json,random,statistics,math,shutil
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'grouping')]
import readiness
from probe import run,SEED
from forecast import tokenizer,cli
from io import BytesIO
class Instrument(readiness.Observation):
    def __init__(self,count,path):
        super().__init__(count,False)
        self.path=path
        self.events=[]
    def make(self,config,work,profile):
        self.profile=profile
        dest=profile/'meter';dest.mkdir()
        shutil.copyfile(HERE/'early.ts',dest/'server.ts')
        for name in ('o200k.mjs','next-input.mjs'):
            shutil.copyfile(HERE.parent/'grouping'/name,dest/name)
        shutil.copyfile(self.path,profile/'ranks')
        config['plugins']=[str(dest)]
    def arrival(self):
        path=self.profile/'early'
        self.events.append(sum(b'"estimate"'in s for s in path.read_bytes().splitlines())if path.exists()else 0)
    def finish(self,profile):
        self.probes=[json.loads(x)for x in (profile/'early').read_text().splitlines()]
    def watch(self,pipe,profile,captured):
        for line in pipe:captured.append(line)
        self.predicted=[]
        self.stats=cli(BytesIO(b''.join(captured)),self.count,self.predicted.append)

def profile(path,count,size,debug=False):
    data=SEED|{'pattern.txt':''.join('sample_%04d = %d + 1\n'%(j,j)for j in range(960)),
               'words.txt':'古い住所\nl’ancienne adresse\n⚪️⚫️\n'}
    if size=='edge':
        script=[[('read',dict(path=p))]for p in ['missing.py','words.txt','private.py','rates.py']]
        wanted=[False,True,False,True]
    else:
        n,limit={'large':(8,256),'medium':(4,64),'small':(2,2)}[size]
        script=[[('read',dict(path='pattern.txt',limit=limit,offset=1+((j%3)*25+i*9)))for j in range(n)]for i in range(4)]
        wanted=[True]*4
    o=Instrument(count,path)
    req,c,w=run(script,extension=False,custom=o.make,files=data,observe=o)
    assert w==data and len(req)==5 and len(c)==sum(map(len,script))
    # Check every submitted action and result against the actual client event.
    byid={v['id']:v for v in c}
    assert len(byid)==len(c)
    for step,doc in enumerate(req):
        prior=[m for m in doc['messages']if m['role']=='assistant']
        shown=[m for m in doc['messages']if m['role']=='tool']
        assert len(prior)==step and len(shown)==sum(map(len,script[:step]))
        at=0
        for i,m in enumerate(prior):
            for j,(request,wanted_call) in enumerate(zip(m['tool_calls'],script[i],strict=True)):
                action=request['function'];cid=request['id']
                assert (action['name'],json.loads(action['arguments']))==wanted_call
                event=byid[cid];result=shown[at];at+=1
                assert result['tool_call_id']==cid and event['state']['input']==wanted_call[1]
                if wanted[i]:
                    assert event['state']['status']=='completed' and event['state']['output']==result['content']
                else:
                    assert event['state']['status']=='error' and 'error' in json.loads(result['content'])
        assert at==len(shown)
    if debug:print(json.dumps(dict(events=o.events,log=o.probes,expected=o.predicted)))
    assert len(o.predicted)==sum(wanted)
    event=lambda name:[p for p in o.probes if p['type']==name]
    ctx,model,http,load=[event(name)for name in ('context','model.request','http.request','load')]
    assert len(load)==1 and not event('problem')
    assert len(model)==len(http)==len(ctx)==5
    assert 'estimate'not in ctx[0]and o.events[0]==0
    earlier=0;rows=[]
    for i,yes in enumerate(wanted,1):
        d=ctx[i]
        exact=yes and earlier<len(o.predicted) and d.get('estimate')==o.predicted[earlier]
        withheld=not yes and 'estimate'not in d
        valid=(exact if yes else withheld)
        earlier+=yes
        rows.append(dict(expected=yes,exact=exact,withheld=withheld,
            model=valid and model[i]['ready']==earlier and model[i]['contexts']==i+1,
            http=valid and http[i]['ready']==earlier and http[i]['contexts']==i+1,
            server=valid and o.events[i]==earlier,
            fetch_us=round(d['context']*1000),count_us=round(d['count']*1000),
            elapsed_us=round(d['ms']*1000)))
    return round(load[0]['ms']*1000),rows
def quantile(xs):
    a=sorted(xs)
    return dict(min=a[0],median=statistics.median(a),p90=a[math.ceil(.9*len(a))-1],max=a[-1])
def summary(rows):
    return dict(n=len(rows),
        **{k:sum(v[k]for v in rows)for k in ('expected','exact','withheld','model','http','server')},
        **{k:quantile([v[k]for v in rows])for k in ('fetch_us','count_us','elapsed_us')})
def suite(path,count):
    sizes=['small','large','medium']*8
    random.Random(162336).shuffle(sizes)
    times=[];by={}
    for size in sizes+['edge']*3:
        t,rows=profile(path,count,size)
        times.append(t);by.setdefault(size,[]).extend(rows)
        if size!='edge':by.setdefault('main',[]).extend(rows)
    return dict(load_us=quantile(times),**{k:summary(v)for k,v in by.items()})
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    path=Path(sys.argv[1]);count=tokenizer(path)
    if len(sys.argv)>2:profile(path,count,sys.argv[2],True)
    else:print(json.dumps(suite(path,count),sort_keys=True,indent=2))
