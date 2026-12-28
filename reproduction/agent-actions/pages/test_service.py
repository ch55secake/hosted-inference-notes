"""Independent LF page oracle and capacity tests. Optional zstd byte simulation."""
import json,sys,random
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from service import page,Page,Buffers,Unsupported,CHUNK,BODY,COUNT

def simple(x,p,k):
    lines=x.decode().removesuffix('\n').split('\n')
    offset=p or 1
    if offset>len(lines):
        end=len(lines)
        a=max(0,end-min(100,k or 100))
        while len('\n'.join(lines[a:]).encode())>BODY:a+=1
        return Page(a+1,tuple(lines[a:]),None,True)
    a=offset-1 if offset>=1 else max(0,len(lines)+offset)
    last=min(len(lines),a+min(2000,k or 2000))
    idx=a
    lengths=[len(v.encode())for v in lines]
    total=0
    while idx<last and total+lengths[idx]+(idx!=a)<=BODY:
        total+=lengths[idx]+(idx!=a)
        idx+=1
    return Page(a+1,tuple(lines[a:idx]),idx+1 if idx<len(lines)else None,False)

def fixtures():
    rng=random.Random(74114)
    for x in [b'z',b'\n',b'\n\n',b' \n\n\n',b'a\n\nb',b'x'*BODY+b'\ny\n',
              b'a\n'*(CHUNK//2),b'x\n'*2001,b'x'*(BODY-2)+b'\nx\ny', 'x\n\ufeffy'.encode()]:
        for i,k in [(None,None),(1,1),(2,None),(0,4),(2001,2),(-3,2),(-1,1),(999999,4)]:
            yield x,i,k
    for _ in range(1000):
        rows=[rng.choice(['row','\t','💡','x'*145,'字','a','é','',str(rng.randrange(100))])for _ in range(rng.randint(1,60))]
        x=('\n'.join(rows)+rng.choice(['\n',''])).encode()
        yield x or b'\n',rng.choice([-10,-40,-1,0,1,2,5,100]),rng.choice([1,2,None,20,2000,10000])
def refused(fn,*args):
    try:fn(*args)
    except Unsupported:return 1
    raise AssertionError()
def suite():
    c=Counter()
    for body,first,size in fixtures():
        a=page(body,first,size)
        assert a==simple(body,first,size)
        c.update(views=1,past=a.past,truncated=a.next is not None)
    for buf in (b'',b'\r',b'\x00',b'\xff',b'\xef\xbb\xbfhi',b'x'*(BODY+1),b'z\n'*(CHUNK//2)+b'!'):
        c['refusals']+=refused(page,buf)
    for p,k in [(True,0),(None,-1),(1,False),(1.5,None)]:
        c['refusals']+=refused(page,b'a',p,k)
    rng=random.Random(882001)
    for limit in (0,2,3,5,10,32,256):
        for single in [True,False]:
            cache=Buffers(limit,single)
            model=[]
            for _ in range(800):
                incoming=[]
                for j in range(rng.randint(1,5)):
                    key=rng.choice(['a','b','a','c'])
                    rev=rng.randrange(7)
                    value=(key+str(rev)*rev).encode()
                    reference=next((d for k,r,d in model if (k,r)==(key,rev)),None)
                    assert reference==cache.peek(key,rev)
                    incoming.append((key,rev,value));c['lookups']+=1
                cache.finish(incoming)
                for k,r,d in incoming:
                    model=[v for v in model if not(v[0]==k and (single or v[1]==r))]
                    if len(d)>limit:continue
                    model.append((k,r,d))
                    while sum(len(x[2])for x in model)>limit:model.pop(0)
                assert sum(len(x[2])for x in model)==cache.total
                assert cache.peak<=limit
                for k,r,d in model:assert cache.peek(k,r)==d
                c['batches']+=1
    return c
def wire():
    from transport import Replay,compact,restore,apply
    c=Counter();r=random.Random(14165)
    for _ in range(14):
        sim=Replay(3072)
        for i in range(160):
            path=str(r.randrange(7))
            body=(('fixed line '+path+'\n')*40).encode()
            if r.randrange(3)==1:body+=r.randbytes(r.randrange(1,120))
            sim.add(path,body)
        x=sim.finish()
        assert x['dictionary']<=x['repeat']<=x['independent'] and x['items']==160
        c.update(streams=1,random_bodies=x['items'])
    sim=Replay()
    for i,(body,a,b)in enumerate(fixtures()):
        p=page(body,a,b);v=compact(p)
        assert restore(v)==p and restore(v).display('example',a)==p.display('example',a)
        sim.add(i%9,v);c['round_trips']+=1
    sim.finish()
    for x in (b'',b'1234567',b'\0'*8,b'12345678'):
        c['refusals']+=refused(restore,x)
    for data,prior in [(b'=',None),(b'=x',b'a'),(b'd',None),(b'?',b'x')]:
        c['refusals']+=refused(apply,data,prior)
    return c
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(wire() if sys.argv[1:]==['wire']else suite(),sort_keys=True))
