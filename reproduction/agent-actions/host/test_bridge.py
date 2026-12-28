"""Paired disposable client profiles. No general command path is accepted."""
import json,sys
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import run,tags,SEED,ensure
from bridge import accept,fold,ref,Unsupported,load,dump,binary,same

marks=[
    ('basic', [['r invoice.py','r rates.py']]),
    ('range', [['r1 invoice.py','r2:1 rates.py','r3: rates.py']]),
    ('repeat', [['r invoice.py','r invoice.py']]),
    ('missing', [['r missing.py','r rates.py']]),
    ('mixed_denial', [['r invoice.py','r private.py','r missing.py']]),
    ('all_denied', [['r private.py','r private.py']]),
    ('size12', [['r rates.py','r invoice.py']*6]),
    ('unicode', [['r café 東京.py','r my file.py']]),
    ('patterns', [[['g','price','invoice.py'],['f','invoice*.py']]]),
    ('mixed', [['r rates.py',['g','price','invoice.py'],['f','invoice*.py'],'s false']]),
    ('two', [['r invoice.py','r rates.py'],['r1 rates.py','r private.py']]),
    ('three', [['r invoice.py','r missing.py'],['r1 invoice.py','r2: rates.py'],
                   [['g','price','invoice.py'],'s false','r my file.py']])
]
# A separate hand-written native plan for each group. It is deliberately
# independent of the decoder. 'false' is never authorized.
invoice=('read',{'path':'invoice.py'})
rate=('read',{'path':'rates.py'})
denied=('read',{'path':'private.py'})
missing=('read',{'path':'missing.py'})
space=('read',{'path':'my file.py'})
unicode_path=('read',{'path':'café 東京.py'})
grep=('grep',dict(pattern='price',path='invoice.py'))
glob=('glob',dict(pattern='invoice*.py'))
unavailable=('shell',{'command':'false'})
prefix=('read',dict(path='invoice.py',limit=1))
plans=dict(basic=[[invoice,rate]],
    range=[[prefix,('read',dict(path='rates.py',offset=2,limit=1)),('read',dict(path='rates.py',offset=3))]],
    repeat=[[invoice,invoice]],missing=[[missing,rate]],
    mixed_denial=[[invoice,denied,missing]],all_denied=[[denied,denied]],
    size12=[[rate,invoice]*6],unicode=[[unicode_path,space]],patterns=[[grep,glob]],
    mixed=[[rate,grep,glob,unavailable]],
    two=[[invoice,rate],[('read',dict(path='rates.py',limit=1)),denied]],
    three=[[invoice,missing],[prefix,('read',dict(path='rates.py',offset=2))],[grep,unavailable,space]])
def decline(f):
    try:f()
    except Unsupported:return 1
    raise AssertionError()
def mutations(history,groups):
    total=0
    for key in ('removed','extra','dup_id','swap_results','swap_calls','renamed','other_body',
                'mixed_text','tool_id','tool_name','unbound','unknown','wrong_role','missing_tail'):
        h=deepcopy(history);calls=h[0]['tool_calls']
        if key=='removed':del h[1]
        if key=='extra':h.append(deepcopy(h[-1]))
        if key=='dup_id':calls[1]['id']=calls[0]['id']
        if key=='swap_results':h[1],h[2]=h[2],h[1]
        if key=='swap_calls':calls.reverse()
        if key=='renamed':calls[0]['id']='other'
        if key=='other_body':calls[0]['function']['arguments']='{"no":"arg"}'
        if key=='mixed_text':h[0]['content']='other text'
        if key=='tool_id':h[1]['tool_call_id']=h[2]['tool_call_id']
        if key=='tool_name':calls[0]['function']['name']='other'
        if key=='unbound':del h[1]['content']
        if key=='unknown':h[0]['unknown']=5
        if key=='wrong_role':h[1]['role']='user'
        if key=='missing_tail':h.pop()
        total+=decline(lambda:fold(h,groups))
    return total
def probe_case(name,groups,via):
    working={}
    data=SEED|{'café 東京.py':'# Héllo 東京\n', 'my file.py':'# blank space\n'}
    def setup(cfg,work,profile):
        working['root']=str(work)
        policies=cfg['agents']['build']['permissions']
        policies.extend(dict(action=k,resource='*',effect='allow') for k in ('grep','glob'))
        policies.extend([dict(action='shell',resource='NEVER_AVAILABLE_CONTROL',effect='allow'),
                         dict(action='shell',resource='false',effect='deny')])
    coded=[binary(dump({'q':g}))for g in groups]
    actual=plans[name]
    def response(i):
        def step(doc):
            # The offer must come from the client's own tools. Compare to
            # the static fixture before returning anything to the client.
            if i:
                prev=doc['messages']
                at=next(j for j,m in enumerate(prev) if m['role']=='assistant')
                fold(prev[at:],coded[:i])
            rows=accept(coded[i],tags(doc)) if via else actual[i]
            ensure(same(rows,actual[i]))
            return rows
        return step
    r,c,w=run([response(i)for i in range(len(groups))],extension=False,files=data,custom=setup)
    ensure(w==data and len(r)==len(groups)+1)
    prev=r[-1]['messages']
    at=next(j for j,m in enumerate(prev) if m['role']=='assistant')
    native=prev[at:]
    folded=fold(native,coded)
    results={(p['id']):p for p in c}
    assert len(results)==len(c)==sum(map(len,groups))
    rows=[]
    for i,wanted in enumerate(actual):
        packets=json.loads(folded[i*2+1]['content'])
        assert len(packets)==len(wanted)
        request=folded[2*i]['tool_calls'][0]
        assert request['function']['arguments']==coded[i].decode()
        assert request['id']==folded[i*2+1]['tool_call_id']
        for j,call in enumerate(wanted):
            p=results[ref(i,j)]
            state=p['state'];payload=packets[j]
            assert p['tool']==call[0] and same(state['input'],call[1])
            if call in (missing,denied,unavailable):
                assert state['status']=='error' and 'error'in json.loads(payload)
                if call!=missing:assert json.loads(payload)['error']['type']=='permission.rejected'
            else:
                assert state['status']=='completed' and state['title'] and payload
                assert state['output']==payload
            rows.append((p['id'],p['tool'],state['input'],state.get('title'),state['status'],payload))
    def norm(x):return dump(x).replace(working['root'],'<profile>')
    return norm([rows,native,folded]),dict(groups=len(groups),calls=len(rows),
            success=sum(z[4]=='completed'for z in rows),errors=sum(z[4]=='error'for z in rows),
            mutations=mutations(native,coded) if via else 0,requests=len(r))
def suite():
    result={}
    for name,g in marks:
        a,s=probe_case(name,g,False)
        b,t=probe_case(name,g,True)
        assert json.loads(a)==json.loads(b) and s|{'mutations':t['mutations']}==t,name
        result[name]=t
    malformed=[b'{"q": ["r a","r b"],"q":[]}',b'{}',b'{"q":["r hello"]}',
        b'{"q":["r a","r0 b"]}',b'{"q":["r a",true]}',b'{"q":["r a","s false"]}',
        b'{"q":["r a","r b"],"additional":true}',b'{"q":["r a",["m","v"]]}']
    withheld=sum(decline(lambda:accept(v,['read'])) for v in malformed)
    return dict(paired=result,refused=withheld)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True,indent=2))
