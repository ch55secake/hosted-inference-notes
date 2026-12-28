"""Constructed durable exports only. Assert that no supplied text escapes the CLI."""
from pathlib import Path
import json,sys,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from inspect_export import load,selection,MODES
from phases import parse,project

def suite():
    sample=(D/'export.json').read_bytes()
    report=load(sample)
    assert (report['decisions'],report['timed'],report['duration_ms'])==(3,3,20000)
    states=report['scenarios']
    for name,calls,limit,threshold in zip(MODES,[3,2,2,1],[14000,6300,6300,1300],[1000]*3+[None]):
        row=states[name]
        assert row['calls']==calls and row['maximum_ms']==limit and row['minimum_integer_ms']==threshold
        assert type(row['positive'])is int
        assert row['gain_by_cap_ms']['1000']==(1000 if name=='direct_interval'else 2000)
    cases=[parse(json.loads(s))for s in (D/'phase-example.jsonl').read_text().splitlines()]
    assert project(cases,'service')['maximum_ms']==states['all_tools']['maximum_ms']
    def make():
        doc=json.loads(sample)
        a=doc['messages'][1]
        return doc,a,a['content'][0]
    def check(d):return load(json.dumps(d).encode())
    for field,value in [('created',-1),('created',True),('ran',400),('ran',2110),
                        ('completed',900),('completed',11400),('ran',None)]:
        doc,a,p=make();p['time'][field]=value
        v=check(doc)
        assert v['incomplete']==1 and v['omitted_ms']==11100
        assert v['scenarios']['all_tools']['maximum_ms']==5000
        assert v['scenarios']['direct_interval']['calls']==0
    doc,a,p=make();a['time'].pop('firstToken')
    v=check(doc);assert v['timed']==2 and v['duration_ms']==8900 and v['decisions']==3
    doc,a,p=make();p['state']['status']='error'
    assert check(doc)['incomplete']==1
    doc,a,p=make();p['state']['input'].clear()
    assert check(doc)['no_shell_text']==1
    doc,a,p=make();p['state']['metadata']['exit']=1
    assert selection(p)==(True,True,3000)
    p['state']['metadata']['exit']=False
    assert selection(p)==(True,True,None)
    doc,a,p=make();p['state']['input']['command']+=' | head'
    assert selection(p)==(True,True,None)
    bad=[b'{}',b'{"info":{},"messages":[]}',b'{"info":{},"info":{},"messages":[]}',b'\xff',b'NaN',b'[]']
    doc,a,p=make();doc['messages'].append(a)
    bad.append(json.dumps(doc).encode())
    doc,a,p=make();a['content'].append({'name':'invalid'})
    bad.append(json.dumps(doc).encode())
    doc,a,p=make();p.pop('state')
    bad.append(json.dumps(doc).encode())
    for data in bad:
        try:load(data)
        except (KeyError,ValueError,TypeError):pass
        else:raise AssertionError('invalid input accepted')
    token=b'PRIVATE_SENTINEL_X_LEAK'
    doc,a,p=make();p['state']['input']['command']='echo '+token.decode()
    a['content'].append(dict(type='text',text=token.decode()))
    direct=json.dumps(doc).encode()
    for data,args,want in [(sample,[],0),(direct,[],0),(direct+token,[],2),(sample,[token.decode()],2)]:
        run=subprocess.run([sys.executable,'-ISB',str(D/'inspect_export.py'),*args],
           capture_output=True,input=data,timeout=15)
        assert run.returncode==want and token not in run.stdout+run.stderr
        if want:assert not run.stdout and run.stderr.startswith(b'No report.')
        else:assert not run.stderr and json.loads(run.stdout)==load(data)
    return dict(modes=len(MODES),invalid_exports=len(bad),invalid_tool_times=7,isolated_cli=4)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
