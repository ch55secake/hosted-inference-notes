"""Disposable synthetic sessions only, restricted to loopback."""
import tempfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler
from threading import Thread
import json,sys,os,shutil,subprocess,argparse
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'host'))
from isolated import KEY,Receiver,ensure,pack,digest,isolated,settings,project
from probe import SEED,BIN,TITLE,PROMPT,SENTINEL,frame
HERE=R/'host'
FILES=SEED|{'table.txt':''.join(f'unit_{i:04d} = ({i}, 101, 202)\n' for i in range(1100))}
def reports(p):
    v=p/'records'
    return [json.loads(line) for line in v.read_bytes().splitlines()]if v.exists()else []

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        try:self.reply()
        except Exception as ex:
            self.server.errors.append(type(ex).__name__)
            self.send_error(400)
    def reply(self):
        s=self.server
        ensure(self.client_address[0]=='127.0.0.1' and self.path=='/v1/chat/completions')
        ensure(self.headers.get('Authorization')=='Bearer '+KEY)
        size=int(self.headers['Content-Length']);ensure(0<size<1_500_000)
        wire=self.rfile.read(size)
        ensure(SENTINEL.encode()not in wire)
        d=json.loads(wire)
        model=d['model']
        ensure(model in ('solve','compaction')and d['stream'] and len(s.models)<10)
        s.models.append(model)
        s.bodies.append(wire)
        s.marks.append(reports(s.profile))
        step=s.models.count('solve')
        usage=s.primer if step==1 else 10000
        if model=='compaction':
            reply='## Objective\nCheck the invoice.\n## Next Move\nRead the tax rates.'
        elif step==1:reply='I will check the arithmetic.'
        elif step==2:reply=[('read',dict(path='table.txt'))]
        elif step==3:reply=[('read',dict(path='rates.py'))];usage=116000
        elif step==4:reply=[('read',dict(path='invoice.py'))]
        else:reply='I reviewed the invoice.'
        end=b'data: [DONE]\n\n'
        body=frame(reply,step).replace(b'"model":"solve"',b'"model":"'+model.encode()+b'"')
        ensure(body.endswith(end))
        tick=dict(id='chatcmpl-study',object='chat.completion.chunk',model=model,created=1,choices=[],
            usage=dict(prompt_tokens=usage,completion_tokens=40,total_tokens=usage+40))
        body=body[:-len(end)]+b'data: '+pack(tick)+b'\n\n'+end
        self.send_response(200);self.send_header('Content-Type','text/event-stream')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

def resume(folder,p,sid,hours,notice=False):
    # A session made entirely by this program. Backdate just its artificial
    # clock records, then use the public import path with a fresh disposable home.
    doc=json.loads(isolated(folder,p,['session','export',sid]))
    ensure(doc['info']['title']==TITLE)
    ensure([m['type']for m in doc['messages']]==['user','assistant','idle'])
    for record in [doc['info'],*doc['messages']]:
        for k,v in list(record['time'].items()):
            if type(v)is int:record['time'][k]-=hours*3600000
    if notice:
        last=doc['messages'][-1]
        key=last['id']
        doc['messages'].append(dict(id=key[:-1]+('z'if key[-1]!='z'else'y'),
            type='system',text='The fixture contains an invoice.',description='Fixture notice',
            time=dict(created=last['time']['created']+1)))
    prior=folder/'prior';prior.mkdir()
    for sub in ('home','tmp','data','state','cache'):
        (p/sub).rename(prior/sub)
        (p/sub).mkdir()
    src=folder/'constructed.json';src.write_bytes(pack(doc))
    result=isolated(folder,p,['session','import',str(src)])
    ensure(sid.encode()in result)
    again=json.loads(isolated(folder,p,['session','export',sid]))
    ensure(again['messages']==doc['messages'])
    return doc['messages'][1]['time']['streamed']

def check_export(doc,mode,signals,path,node):
    if not node or mode in ('plain','wrong','variant'):return 0
    flag=[]if mode=='light'else['--approximate']if mode=='estimate'else[str(path.resolve())]
    child=subprocess.run([node,str(R/'grouping/report.mjs'),*flag],input=pack(doc),
        env={'PATH':'/usr/bin:/bin','LANG':'C'},capture_output=True,timeout=15)
    ensure(not child.returncode and not child.stderr)
    data=json.loads(child.stdout)['results']
    which='with_system'if mode=='system'else'strict'
    counts=[data[k]['flagged']for k in ('tool','after_compaction','resumed','extra_system')]
    ensure(data[which]['n']==6 and data[which]['flagged']==len(signals),str((mode,counts,len(signals))))
    ensure(counts[0]==signals.count(1)+signals.count(5) and counts[1]==signals.count(2))
    ensure(counts[2]+(counts[3]if mode=='system'else 0)==signals.count(3))
    return 1

def capture(folder,path,mode,hours,primer,notice=False,near=False,node=None):
    work=folder/'work';p=folder/'profile'
    if not work.exists():work.mkdir()
    for child in ('home','tmp','data','config/opencode','state','cache'):(p/child).mkdir(parents=True)
    files=dict(FILES)
    if near:files['table.txt']=''.join(files['table.txt'].splitlines(True)[:502])
    for name,text in files.items():(work/name).write_text(text)
    with Receiver(('127.0.0.1',0),Handler)as s:
        s.models=[];s.errors=[];s.bodies=[];s.marks=[];s.profile=p;s.primer=primer
        cfg=settings(s.server_port,True,'supplied')
        for v in cfg['providers']['lab']['models'].values():v['limit']={'context':128000,'output':8000}
        cfg['compaction']={'auto':True,'background':False,'buffer':28000,'keep':{'tokens':15000}}
        cfg['agents']['build']['steps']=9
        cfg['agents']['summary']={'disabled':True}
        if mode!='plain':
            d=p/'meter';d.mkdir()
            shutil.copyfile(HERE/'boundary-control.ts',d/'server.ts')
            for name in ('warn.ts','boundary.mjs','light.mjs','threshold.mjs','next-input.mjs','o200k.mjs'):
                shutil.copyfile(R/'grouping'/name,d/name)
            if mode not in ('light','estimate'):shutil.copyfile(path,p/'ranks')
            (p/'mode').write_text(mode)
            cfg['plugins']=[str(d)]
        (p/'config/opencode/opencode.jsonc').write_bytes(pack(cfg))
        t=Thread(target=lambda:s.serve_forever(.025),daemon=True);t.start()
        try:
            sid=None;parts=[]
            for i,text in enumerate(['Prepare to check a workshop invoice.',PROMPT,'Report what you saw.']):
                args=['run','--format','json','--agent','build','--model','lab/solve']
                args+=['--session',sid] if sid else ['--title',TITLE]
                raw=isolated(folder,p,args+[text])
                ensure(SENTINEL.encode() not in raw)
                data=[json.loads(v)for v in raw.splitlines()if v]
                ensure(data and not any(v['type']=='error' for v in data))
                if not sid:sid=data[0]['sessionID']
                ensure(all(e['sessionID']==sid for e in data))
                for event in data:
                    if event['type']!='tool_use':continue
                    part=event['part'];state=part['state']
                    ensure(state['status']=='completed' and part['tool']=='read')
                    parts.append((state['input'],state['title'],state['output']))
                if i==0:past=resume(folder,p,sid,hours,notice)
            doc=json.loads(isolated(folder,p,['session','export',sid]))
            ensure(doc['info']['title']==TITLE and not s.errors)
            ensure(len(parts)==3 and [v[0]['path']for v in parts]==['table.txt','rates.py','invoice.py'])
            ensure({name:(work/name).read_text()for name in files}==files)
            observed=[m for m in doc['messages']if m['type']=='user']
            ensure(len(observed)==3)
            ensure(hours*3600000<=observed[1]['time']['created']-past<(hours+1)*3600000)
            ensure(s.models==['solve']*3+['compaction']+['solve']*3)
            seen=reports(p)
            ensure(s.marks[-1]==seen)
            expected=[0,3 if hours>8 and primer>=8192 else 0,1,0,2,0,0]
            if notice and mode!='system':expected[1]=0
            if near:expected[2]=5 if mode=='estimate'else 0
            if mode not in ('guarded','throw','system','light','estimate'):expected=[0]*7
            # Compare data present at each independent receiver arrival to the
            # data already seen inside the HTTP request hook in this process.
            old=[];signals=[];in_process=0
            for j,now in enumerate(s.marks):
                ensure(now[:len(old)]==old)
                step=list(now[len(old):]);old=now
                if mode=='plain':
                    ensure(not step);continue
                if j in (0,1,6):in_process=0
                want=expected[j]
                before=[]
                if want:
                    before=[dict(signal=dict(reason=want,threshold=8192))]
                    signals.append(want);in_process+=1
                http=dict(seen=in_process,primary=s.models[j]=='solve')
                ensure(step==before+[http],str((mode,j,want,step)))
            return s.bodies,pack(parts),signals,check_export(doc,mode,signals,path,node)
        finally:s.shutdown();t.join()

def suite(path,select='all',node=None):
    ensure(__debug__ and digest(Path(shutil.which('opencode')).read_bytes())==BIN)
    os.umask(0o077);out={}
    jobs=[('long',9,10000),('short',1,10000),('below',9,8191),('exact',9,8192)]
    jobs.extend([('system',9,10000),('near',9,10000)])
    if select!='all':jobs=[j for j in jobs if j[0]==select]
    for name,gap,units in jobs:
        with project()as root,tempfile.TemporaryDirectory(prefix='hin-move-',dir='/private/tmp')as storage:
            def trial(mode):
                raw,events,hits,audit=capture(root,path,mode,gap,units,name=='system',name=='near',node)
                done=Path(storage)/mode;done.mkdir()
                for p in list(root.iterdir()):p.rename(done/p.name)
                return raw,events,hits,audit
            raw,events,_,_=trial('plain')
            modes=('guarded','wrong','throw','variant')if name=='long'else ('guarded',)
            if name=='system':modes=('guarded','system')
            if name=='long':modes+=('light',)
            if name=='near':modes=('light','estimate')
            for mode in modes:
                wire,calls,hits,audit=trial(mode)
                pairs=list(zip(raw,wire,strict=True))
                out[name+'_'+mode]=dict(requests=len(pairs),primary=6,
                    identical=sum(a==b for a,b in pairs),equal_json=sum(json.loads(a)==json.loads(b)for a,b in pairs),
                    same_tools=int(calls==events),tool=hits.count(1),summary=hits.count(2),resumed=hits.count(3),
                    alerts=len(hits),title=1,estimated=hits.count(5),replay=audit)
    return out
if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('ranks',type=Path)
    args.add_argument('--case',choices=('all','long','exact','short','below','near','system'),default='all')
    args.add_argument('--node')
    o=args.parse_args()
    node=shutil.which(o.node)if o.node else None
    ensure(not o.node or node)
    print(json.dumps(suite(o.ranks,o.case,node),indent=2,sort_keys=True))
