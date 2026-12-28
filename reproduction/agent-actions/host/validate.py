"""Reproducible macOS client checks with temporary synthetic sources only."""
from __future__ import annotations
from pathlib import Path
import re,json,sys,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from exercise import prepare,handle,F,patch
from probe import run,tags,pack,ensure,SEED,BIN

def outputs(r):return [x['content']for x in r[-1]['messages']if x['role']=='tool']
def record(name,r,c):
    return dict(case=name,requests=len(r),calls=len(c),tools=[z['tool']for z in c],
                statuses=[z['state']['status']for z in c],
                outputs=len(outputs(r)))

def check_reads():
    cases=[
        ('basic',['r invoice.py','r rates.py'],[{'path':F},{'path':'rates.py'}]),
        ('range',['r1 invoice.py','r2:2 rates.py'],[{'path':F,'limit':1},{'path':'rates.py','offset':2,'limit':2}]),
        ('repeated',['r invoice.py','r invoice.py'],[{'path':F}]*2),
        ('blank',['r blank.txt','r1 rates.py'],[{'path':'blank.txt'},{'path':'rates.py','limit':1}]),
        ('mixed',['r invoice.py','r private.py'],[{'path':F},{'path':'private.py'}]),
        ('missing',['r invoice.py','r missing.py'],[{'path':F},{'path':'missing.py'}]),
        ('denied',['r private.py','r private.py'],[{'path':'private.py'}]*2),
        ('twelve',['r rates.py','r invoice.py']*6,[{'path':'rates.py'},{'path':F}]*6)]
    results=[]
    for name,q,inputs in cases:
        native=[[('read',x)for x in inputs]]
        compact=[[('reads',dict(q=q))]]
        r,c,w=run(native,extension=False)
        b,d,x=run(compact)
        assert len(r)==len(b)==2 and len(c)==len(inputs)and len(d)==1
        assert 'read'in tags(b[0]) and 'reads'in tags(b[0]) and 'revise'not in tags(b[0])
        assert 'reads'not in tags(r[0]) and set(tags(r[0]))<=set(tags(b[0]))
        assert w==x==SEED
        hits=0;messages=outputs(r)
        assert len(messages)==len(q)and len(outputs(b))==1
        composite=outputs(b)[0]
        if name=='denied':
            assert d[0]['state']['status']=='error'
            composite=json.loads(composite)['error']['message']
        else:assert d[0]['state']['status']=='completed'
        errors=0
        for i,txt in enumerate(messages):
            if txt.startswith('{"error"'):
                marker='Read '+str(i+1)+' failed. '+json.loads(txt)['error']['message']
                errors+=1
            else:
                marker='Read '+str(i+1)+'\n\n'+txt
                hits+=1
            assert marker in composite,(name,i,'dispatch order')
            composite=composite.split(marker,1)[-1]
        row=dict(pair=name,native=record('native',r,c),group=record('reads',b,d),matching_text=hits,matching_errors=errors)
        results.append(row)
    for n,q in [('escape',['r invoice.py','r ../off.py']),('no_shell',['r invoice.py','s do-nothing']),
                ('bad_size',['r2001 invoice.py','r rates.py']),('zero',['r0 invoice.py','r rates.py'])]:
        r,c,w=run([[('reads',dict(q=q))]])
        assert w==SEED and len(r)==2 and len(c)==1 and c[0]['state']['status']=='error'
        assert 'Request rejected before reading'in outputs(r)[0] and 'return units'not in outputs(r)[0]
        results.append(dict(pair=n,group=record('reads',r,c)))
    return results

def check_edit(case):
    data=dict(SEED)
    if case in ('duplicate','context'):
        data[F]+='    return units + price\n'
    if case=='marker':data[F]='*** End Patch\n#-345679/8\nline\n'
    if case=='blank':data[F]='\n\n'
    expected=dict(data);box={}
    def config(cfg,work,profile):
        prepare(cfg,work,profile);box['work']=work
        if case=='denied':
            cfg['agents']['build']['permissions'].append(dict(action='edit',resource=F,effect='deny'))
    def quote(doc):
        code=handle(doc)
        need='#-'+code+'/2';path=F;new='    return units * price'
        if case=='native':return [('patch',dict(patchText=patch('-    return units + price')))]
        if case=='stale':
            changed='# File changed elsewhere\n'+data[F]
            (box['work']/F).write_text(changed)
            expected[F]=changed
        if case=='context':need='# '+code+'/1\n'+need
        if case=='wrong':need='#-'+('123456'if code!='123456'else'123457')+'/2'
        if case=='other_file':path='rates.py'
        if case=='malformed':need='#-'+code+'/20-2'
        if case=='raw':need='-    return units + price'
        if case=='overshoot':need='#-'+code+'/2-4'
        if case=='marker':need='#-'+code+'/1-2';new='*** Begin Patch'
        if case=='unbound':need='#-000000/2'
        if case=='gap':need='# '+code+'/1\n#-'+code+'/3'
        if case=='multifile':new+=' \n*** Update File: rates.py\n@@\n-VAT = 0.20\n+VAT = 0.1'
        return [('revise',{'patchText':patch(need,path,new)})]
    init=[('read',dict(path=F))]
    if case=='grouped':init=[('reads',dict(q=['r invoice.py','r rates.py']))]
    script=[init,quote]
    if case=='retired':script.append(quote)
    r,c,w=run(script,custom=config,files=data)
    good=case in ('native','positive','context','retired','marker','grouped')
    assert 'revise'in tags(r[0])and 'patch'in tags(r[0])
    assert len(r)==1+len(script)and len(c)==len(script)
    assert c[0]['state']['status']=='completed'
    assert (c[1]['state']['status']=='completed')==good,(case,'status')
    if good:
        expected[F]='*** Begin Patch\nline\n'if case=='marker'else data[F].replace('units + price','units * price',1)
        assert 'Success.'in outputs(r)[1]
    if case=='denied':assert 'Permission denied'in outputs(r)[1]
    if case=='stale':assert 'displayed version changed'in outputs(r)[1]
    if case=='retired':assert c[2]['state']['status']=='error'
    assert w==expected,(case,'file comparison')
    return record(case,r,c)|dict(accepted=good,expected_files=len(expected))

def suite():
    reads=check_reads()
    changes=[check_edit(n)for n in ['native','positive','grouped','context','retired','marker','duplicate','blank','wrong','denied','stale','other_file','malformed','raw','overshoot','unbound','gap','multifile']]
    return dict(executable=BIN,read_cases=reads,edit_cases=changes)

if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),indent=2,sort_keys=True))
