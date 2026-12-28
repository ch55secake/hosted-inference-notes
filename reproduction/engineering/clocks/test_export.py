"""Aggressive malformed-data and quiet-output controls. Synthetic exports only."""
from pathlib import Path
import sys,subprocess,json,copy
HERE=Path(__file__).resolve().parent
sample=json.loads((HERE/'example.json').read_bytes())
secret='do-not-return-this-value'
def check(q,ok=True,extra=()):
    data=json.dumps(q).encode()if type(q)!=bytes else q
    p=subprocess.run([sys.executable,'-ISB',str(HERE/'inspect_export.py'),*extra],input=data,capture_output=True,timeout=15,env={})
    assert secret.encode()not in p.stdout+p.stderr
    if ok:
        assert p.returncode==0 and not p.stderr
        return json.loads(p.stdout)
    else:
        assert p.returncode==2 and not p.stdout and p.stderr.startswith(b'No report.')
def main():
    ref=check(sample)
    assert ref==json.loads((HERE/'example-report.json').read_bytes())
    assert ref['phases']['patch']['combined_ms']==2202 and ref['phases']['patch']['call_to_end_ms']==12
    assert ref['multi_tool']['ideal_advance_ms']==400
    for entry in [None,{},[1],b'{"messages":[],"info":{},"messages":[]}',b'\x87',b'[',b'{"type":"tool_use"}\n{}',
                  {'info':{},'messages':[{'id':secret,'type':'assistant','content':None}]},
                  {'info':{},'messages':[{'id':secret,'type':'assistant','content':[],'time':{'completed':False}}]*2}]:
        check(entry,False)
    mixed=copy.deepcopy(sample)
    l=mixed['messages'][1]['content']
    l[0]['name']=secret
    l[1]['time'].pop('ran')
    l[1]['state']['input']={'command':secret}
    l[1]['state']['content']=[{'text':secret}]
    mixed['messages'][0]['id']=secret
    one=check(mixed)
    assert one['included']==2 and one['omitted_clock']==1 and one['multi_tool']['n']==0 and one['phases']['other']['n']==1
    for stamp in (0,True,130.1,998899,None,'0'):
        q=copy.deepcopy(sample)
        q['messages'][0]['content'][0]['time']['ran']=stamp
        assert check(q)['omitted_clock']==1
    l[0]['state']['status']='error'
    missing=check(mixed)
    assert missing['omitted_incomplete']==missing['omitted_clock']==1
    mixed['messages'][0]['content'][0]['time'].pop('ran')
    check(mixed,False)
    check(sample,False,[secret])
    print('Export controls passed')
if __name__=='__main__':main()
