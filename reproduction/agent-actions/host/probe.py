"""Controlled OpenCode exercise. Isolated profile, synthetic inputs, one fixed loopback receiver."""
from __future__ import annotations
import json,sys,os,hashlib,shutil,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from isolated import KEY,Receiver,ensure,pack,digest,isolated,settings,project
BIN='c9590fb67689521185e5f7d640c34ac40a7bde4a4cd5bc11aefb5c73d78e2edc'
TITLE='Price calculation for the workshop invoice'
PROMPT='Inspect the workshop invoice before making changes. Keep the fixture files independent.'
SEED={'invoice.py':'def subtotal(units, price):\n    return units + price\n',
      'rates.py':'VAT = 0.20\nSERVICE = 2\nFEE = 5\n',
      'private.py':'DISALLOWED_CONTROL_6285164\n','blank.txt':'\n\n'}
SENTINEL='DISALLOWED_CONTROL_6285164'

def frame(choices,step=0):
    def event(data,finish):
        z={'id':'chatcmpl-study','object':'chat.completion.chunk','created':1,'model':'solve',
           'choices':[{'index':0,'delta':data,'finish_reason':finish}]}
        return b'data: '+pack(z)+b'\n\n'
    if type(choices)is str:
        return event({'role':'assistant','content':choices},None)+event({},'stop')+b'data: [DONE]\n\n'
    # A local protocol stimulus. No usage from a provider.
    out=b''
    for index,(name,value)in enumerate(choices):
        func={'name':name,'arguments':pack(value).decode('utf8')}
        out+=event({'role':'assistant','tool_calls':[{'id':'call_lab_'+str(step)+'_'+str(index),'type':'function','index':index,'function':func}]},None)
    return out+event({},'tool_calls')+b'data: [DONE]\n\n'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        try:self.reply()
        except Exception as e:
            self.server.codes.append(type(e).__name__)
            self.send_error(400)
    def reply(self):
        s=self.server
        if s.observe:s.observe.arrival()
        ensure(self.client_address[0]=='127.0.0.1' and self.path=='/v1/chat/completions')
        ensure(self.headers.get('Authorization')=='Bearer '+KEY)
        size=int(self.headers['Content-Length']);ensure(0<size<1_500_000)
        raw=self.rfile.read(size)
        doc=json.loads(raw)
        if s.observe and hasattr(s.observe,'body'):s.observe.body(raw)
        ensure(doc['model']in ('solve','gpt-6.3-astra')and doc['stream']and len(s.req)<min(130,max(6,len(s.actions)+1)))
        ensure(SENTINEL.encode()not in raw)
        i=len(s.req);s.req.append(doc)
        z=s.actions[i]if i<len(s.actions)else 'Checked the workshop invoice.'
        if callable(z):z=z(doc)
        body=frame(z,i)
        if s.observe:body=s.observe.usage(body,i)
        self.send_response(200);self.send_header('Content-Type','text/event-stream')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

def run(script,*,extension=True,allow_read=True,files=None,custom=None,observe=None):
    ensure(__debug__ and digest(Path(shutil.which('opencode')).read_bytes())==BIN)
    os.umask(0o077)
    with project()as folder:
        work=folder/'work';profile=folder/'profile'
        for child in ('home','tmp','data','config/opencode','state','cache'):(profile/child).mkdir(parents=True)
        for path,value in (files or SEED).items():
            dest=work/path;ensure(dest.resolve().is_relative_to(work) and path not in ('','.'))
            dest.parent.mkdir(exist_ok=True,parents=True);dest.write_text(value)
        with Receiver(('127.0.0.1',0),Handler)as s:
            s.actions=script;s.req=[];s.codes=[];s.work=work;s.observe=observe
            server=threading.Thread(target=lambda:s.serve_forever(0.025),daemon=True)
            server.start()
            try:
                cfg=settings(s.server_port,True,'supplied')
                if extension:
                    src=HERE/'plugin'
                    p=profile/'plugin';p.mkdir()
                    for file in src.iterdir():
                        if file.suffix in ('.ts','.mjs'):shutil.copyfile(file,p/file.name)
                    cfg['plugins']=[str(p)]
                policies=cfg['agents']['build']['permissions']
                if not allow_read:policies.append({'action':'read','resource':'*','effect':'deny'})
                policies.append({'action':'read','resource':'private.py','effect':'deny'})
                if custom:custom(cfg,work,profile)
                (profile/'config/opencode/opencode.jsonc').write_bytes(pack(cfg))
                args=['run','--format','json','--model',cfg['model'],'--agent','build','--title',TITLE,PROMPT]
                raw=isolated(folder,profile,args,observe)
                if observe:observe.finish(profile)
                ensure(SENTINEL.encode()not in raw)
                events=[json.loads(z)for z in raw.splitlines()if z]
                ensure(events and not s.codes)
                ensure(len({p['sessionID']for p in events})==1)
                calls=[z['part']for z in events if z['type']=='tool_use']
                ends=[z['part']for z in events if z['type']=='step_finish']
                ensure(ends and ends[-1]['reason']=='stop')
                return s.req,calls,{p:str((work/p).read_text())for p in (files or SEED)}
            finally:
                s.shutdown();server.join()

def tags(req):
    return [t['function']['name']for t in req.get('tools',[])]
if __name__=='__main__':
    requests,tools,stored=run([[('reads',{'q':['r invoice.py','r2:2 rates.py']})]])
    print(json.dumps(dict(requests=len(requests),names=tags(requests[0]),
         calls=[(t['tool'],t['state']['status'],len(t['state'].get('output','')))for t in tools],
         has_invoice=b'units + price'in pack(requests[-1]),has_rates=b'SERVICE = 2'in pack(requests[-1]))))
