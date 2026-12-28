"""Paired check of a passive route-bound observer in disposable local profiles."""
import json,sys,shutil,tempfile
from contextlib import contextmanager
from unittest.mock import patch as replace_attr
from pathlib import Path
from io import BytesIO
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'grouping')]
import probe
from probe import run,SEED,pack
from exercise import patch,F,prepare
from forecast import cli,tokenizer
from readiness import Observation

class Observer(Observation):
    def __init__(self,counter,path,mode,edit):
        super().__init__(counter,False)
        self.path=path;self.mode=mode;self.edit=edit
        self.ticks=[];self.values=[];self.wire=[]
    def body(self,data):self.wire.append(data)
    def make(self,cfg,work,profile):
        self.root=work;self.file=profile/'early'
        cfg['agents']['build']['permissions'].extend(dict(action=k,resource='*',effect='allow') for k in ('grep','glob'))
        if self.edit:prepare(cfg,work,profile)
        if self.mode=='plain':return
        d=profile/'meter';d.mkdir()
        body=(HERE/'observer-control.ts').read_text()
        if self.edit:body=body.replace('"different":"solve"','"different":"gpt-6.3-astra"')
        (d/'server.ts').write_text(body)
        for f in ['o200k.mjs','next-input.mjs','observer.mjs','meter.ts']:
            shutil.copyfile(HERE.parent/'grouping'/f,d/f)
        (profile/'test').write_text(self.mode)
        shutil.copyfile(self.path,profile/'ranks')
        cfg['plugins']=[str(d)]
    def arrival(self):
        self.ticks.append(self.file.read_bytes().count(b'"estimate"')if self.file.exists()else 0)
    def finish(self,profile):
        self.notes=[json.loads(row)for row in self.file.read_bytes().splitlines()]if self.file.is_file()else[]
    def watch(self,pipe,profile,captured):
        for row in pipe:captured.append(row)
        self.stats=cli(BytesIO(b''.join(captured)),self.count,self.values.append)
def one(counter,path,mode,script,edit,success):
    data=SEED|{'table.txt':''.join('key_%04d = %d + 1\n'%(j,j)for j in range(1000))}
    o=Observer(counter,path,mode,edit)
    docs,calls,files=run(script,extension=False,custom=o.make,files=data,observe=o)
    assert len(docs)==1+len(script) and len(calls)==sum(map(len,script)) and len(success)==len(script)
    wanted=dict(data)
    if edit:wanted[F]=wanted[F].replace('units + price','units * price')
    assert files==wanted
    pending=[];shown={}
    byid={c['id']:c for c in calls}
    assert len(byid)==len(calls)
    for i,(row,ok) in enumerate(zip(script,success,strict=True)):
        group=[byid['call_lab_'+str(i)+'_'+str(j)]for j in range(len(row))]
        for c,t in zip(group,row,strict=True):
            assert c['tool']==t[0] and c['state']['input']==t[1],(c['tool'],t[0],sorted(c['state']['input']),sorted(t[1]))
            name=c['id'];assert name not in shown
            shown[name]=c['state']['status']
            pending.append((name,c['tool'],c['state']['status'],c['state'].get('title')))
        assert all((c['state']['status']=='completed')==ok for c in group),[(c['tool'],c['state']['status'])for c in group]
    assert len(o.values)==sum(success)
    expected=o.values if mode in ('guarded','throw')else []
    observed=[item['estimate']for item in o.notes if 'estimate'in item]
    assert observed==expected,(len(observed),len(expected))
    wanted=[0]
    for ok in success:wanted.append(wanted[-1]+int(ok and mode in ('guarded','throw')))
    assert o.ticks==wanted
    if mode!='plain':assert [item['seen']for item in o.notes if 'seen'in item]==wanted
    assert [json.loads(x)for x in o.wire]==docs
    return (o.wire,pack(pending),len(observed))

def cases():
    read=lambda p:('read',dict(path=p))
    return [
      ('small',[[read(F),read('rates.py')]]*4,False,[True]*4),
      ('large',[[('read',dict(path='table.txt',offset=1+3*i+11*j,limit=256))for i in range(8)]for j in range(4)],False,[True]*4),
      ('errors',[[read('missing.py')],[read(F)],[read('private.py')],[read('rates.py')]],False,[False,True,False,True]),
      ('search',[[read(F),('grep',dict(pattern='VAT',include='*.py'))],[('glob',dict(pattern='*.py'))]],False,[True]*2),
      ('edit',[[read(F)],[('patch',dict(patchText=patch('-    return units + price')))],[read(F)]],True,[True]*3)
    ]
def suite(path):
    count=tokenizer(path)
    out={}
    for k,script,edit,success in cases():
        with probe.project()as root,tempfile.TemporaryDirectory(prefix="hin-test-",dir="/private/tmp")as store:
            @contextmanager
            def at_root():
                # Empty, identical paths. Never reuse a previous profile.
                (root/'work').mkdir(exist_ok=True)
                yield root
                destination=Path(store)/str(len(list(Path(store).iterdir())))
                destination.mkdir()
                for item in list(root.iterdir()):item.rename(destination/item.name)
            with replace_attr.object(probe,'project',at_root):
                raw,visible,_=one(count,path,'plain',script,edit,success)
                for mode in ('guarded','wrong','throw','variant'):
                    bodies,events,hits=one(count,path,mode,script,edit,success)
                    same=[a==b for a,b in zip(raw,bodies,strict=True)]
                    equivalent=[json.loads(a)==json.loads(b)for a,b in zip(raw,bodies,strict=True)]
                    out[k+'_'+mode]=dict(equal=sum(same),decoded=sum(equivalent),
                        requests=len(same),same_events=visible==events,estimates=hits,
                        eligible=sum(success),calls=sum(map(len,script)))
    return out
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(Path(sys.argv[1])),indent=2,sort_keys=True))
