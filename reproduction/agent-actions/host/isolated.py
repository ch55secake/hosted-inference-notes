"""Based on the local controls of paper 50. Credential-free controlled chat server and OpenCode CLI on macOS.
No model SDKs. No interface other than loopback. Requires the studied v2.6.7 binary.
"""
from pathlib import Path
from contextlib import contextmanager
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import os,subprocess,sys,tempfile,time,json,hashlib,threading,shutil,signal,platform,re

KEY='INERT_LOCAL_VALUE'
def ensure(ok,reason='control failed'):
    if not ok:raise ValueError(reason)
def pack(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
class Receiver(ThreadingHTTPServer):
    def get_request(self):
        stream,address=super().get_request()
        stream.settimeout(6)
        return stream,address
    daemon_threads=False
    block_on_close=True

def settings(port,direct,mode):
    perms=[{'action':'*','resource':'*','effect':'deny'}]+[{'action':k,'resource':'*','effect':'allow'} for k in ('read','edit')]
    cfg={'update':'disable','model':'lab/solve','providers':{'lab':{'name':'Lab','env':['HIN_LAB_KEY'],
        'package':'@opencode/ai/providers/openai-compatible','settings':{'baseURL':f'http://127.0.0.1:{port}/v1'},
        'models':{k:{'name':k} for k in (('solve','title','summary','compaction') if direct else ['solve'])}}},
        'agents':{'build':{'steps':6,'permissions':perms}}}
    if direct:
        for k in ('title','summary','compaction'):cfg['agents'][k]={'model':'lab/'+k}
    if mode=='disabled':cfg['agents']['title']={'disabled':True}
    return cfg

def isolated(path,base,args,observe=None):
    env=dict(PATH='/usr/bin:/bin:/opt/homebrew/bin',HOME=str(base/'home'),TMPDIR=str(base/'tmp'),
         XDG_CONFIG_HOME=str(base/'config'),XDG_DATA_HOME=str(base/'data'),XDG_STATE_HOME=str(base/'state'),
         XDG_CACHE_HOME=str(base/'cache'),OPENCODE_DISABLE_MODELS_FETCH='true',OPENCODE_DISABLE_AUTOUPDATE='true',
         OPENCODE_DISABLE_LSP_DOWNLOAD='true',OPENCODE_DISABLE_CLAUDE_CODE='1',DO_NOT_TRACK='1',
         NO_COLOR='1',HIN_LAB_KEY=KEY)
    oc=shutil.which('opencode',path=os.environ.get('PATH',''))
    ensure(oc is not None and Path(oc).is_absolute(),'opencode missing')
    cmd=['/usr/bin/sandbox-exec','-DUSERHOME='+str(Path.home()),'-DTRIAL='+str(path),
          '-f',str(Path(__file__).with_name('localhost.sb').resolve()),oc,*args,'--standalone']
    proc=subprocess.Popen(cmd,cwd=path/'work',env=env,stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    if observe:
        captured=[];errors=[];failures=[]
        def watch():
            try:observe.watch(proc.stdout,base,captured)
            except Exception as exc:
                failures.append(exc)
                proc.stdout.read()
        readers=[threading.Thread(target=watch),
                 threading.Thread(target=lambda:errors.append(proc.stderr.read()))]
        for t in readers:t.start()
    try:
        if observe:
            proc.wait(timeout=30)
            for t in readers:t.join(3)
            ensure(all(not t.is_alive() for t in readers))
            if failures:raise failures[0]
            stdout=b''.join(captured);stderr=b''.join(errors)
        else:stdout,stderr=proc.communicate(timeout=18)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);proc.wait();raise
    if proc.returncode:
        # Only this disposable process and fabricated data are in scope. Do not dump a transcript.
        raise ValueError('controlled CLI failed '+str(proc.returncode)+' '+digest(stdout+stderr)[:12])
    return stdout
@contextmanager
def project():
    ensure(sys.platform=='darwin' and Path('/usr/bin/sandbox-exec').exists(),'macOS and sandbox-exec required')
    with tempfile.TemporaryDirectory(prefix='hin-wire-',dir='/private/tmp') as temp:
        p=Path(temp)
        ensure(p==p.resolve())
        (p/'work').mkdir()
        yield p
