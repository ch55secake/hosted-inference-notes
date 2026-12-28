"""Differential tests against native 2.6.7 read, with invented contents only."""
import sys,json,random
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'pages')]
from probe import run
from service import page,Unsupported,CHUNK,BODY

def cases():
    data={'a.txt':'alpha\nbeta\ngamma\n','b.txt':'alpha\nbeta\ngamma',
          'c.txt':'\n\n','d.txt':'one\n\n','e.txt':'\n','f.txt':'東京\né\n💡\n',
          'g.txt':'a\n\ufeffselected\nb\n', 'h.txt':' \n\t\n\n\n',
          'rows.txt':''.join(str(i)+'\n'for i in range(2010)),
          'edge.txt':'z'*(BODY-2)+'\nX\nlater\n',
          'width.txt':'x'*BODY+'\ny\n',
          'exact.txt':('x'*31+'\n')*(CHUNK//32)}
    for name,v in data.items():
        for offset,limit in [(None,None),(1,None),(1,1),(2,1),(2,2),(-1,1),(-3,2),(17,2),(10000,1)]:
            yield name,v,offset,limit
    rng=random.Random(293522)
    for j in range(60):
        lines=[rng.choice(['',' \t','',str(rng.randrange(5)),'日本語','x'*128,'test','🐢','🏳️']) for i in range(rng.randint(1,340))]
        body='\n'.join(lines)+rng.choice(['\n',''])
        yield 't'+str(j)+'.txt',body or 'z',rng.choice([-400,-4,1,10,700,None]),rng.choice([1,2,50,300,2000,None])

def trial(tests):
    data={name:body for name,body,_,_ in tests}
    opts=[('read',dict(path=name,**({}if a is None else dict(offset=a)),**({}if b is None else dict(limit=b))))for name,body,a,b in tests]
    req,ev,end=run([opts],extension=False,files=data)
    assert len(ev)==len(tests)and len(req)==2
    # The fixture harness returns text-mode, universal-newline data. Compare directly for LF content.
    assert all(end[k]==v for k,v in data.items()if '\r'not in v)
    byid={e['id']:e['state']for e in ev}
    result=[m for m in req[-1]['messages'] if m['role']=='tool']
    assert len(result)==len(tests)
    for i,(args,m)in enumerate(zip(opts,result)):
        state=byid[m['tool_call_id']]
        assert state['input']==args[1]and m['tool_call_id']=='call_lab_0_'+str(i)
        if state['status']=='completed':
            assert m['content']==state['output']
            yield state['output']
        else:yield None
def suite():
    c=Counter();tests=list(cases())
    # Keep the aggregate returned bytes inside each synthetic request well below the fixture cap.
    for i in range(0,len(tests),8):
        panel=tests[i:i+8]
        for (name,x,a,b),view in zip(panel,trial(panel),strict=True):
            expected=page(x.encode(),a,b)
            c.update(eligible=1,accepted=view is not None,
                     exact=expected.display(name,a)==view,past=expected.past,
                     negative=a is not None and a<0,missing_lf=not x.endswith('\n'),
                     continued=expected.next is not None,at_chunk=len(x.encode())==CHUNK)
            if view is None:c['refused']+=1
            elif expected.display(name,a)!=view:c['different']+=1
    extra=[('windows.txt','a\r\nb\r\n',None,None),('windows.txt','a\r\nb\r\n',1,2),
           ('tiny.txt','a\n\ufeffb\n',2,1),('larger.txt','a\n\ufeffb\n'+('z'*32+'\n')*8000,2,1)]
    a,b,d,e=trial(extra)
    assert all(type(v)is str for v in (a,b,d,e))
    faults=0
    for j in (0,1,3):
        try:page(extra[j][1].encode(),*extra[j][2:])
        except Unsupported:faults+=1
    return dict(native=c,boundary=dict(declined=faults,carriage_whole=a.count('\r'),carriage_page=b.count('\r'),
        embedded_small=d.count('\ufeff'),embedded_large=e.count('\ufeff')))
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True,indent=2))
