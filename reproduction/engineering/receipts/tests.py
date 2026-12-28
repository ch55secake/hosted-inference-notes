"""Synthetic, offline checks. No checkout, provider or application state used."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from collections import Counter
from itertools import product
import argparse,json,random,subprocess,sys,zlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from check import process
from codec import digest,decode,encode,capture,walk,units,wire
from projections import Denied,parse,matches,WHITE,NO_LF
from trail import recover,chain,components
from reenter import with_positions,minus_hint
import archive as ar
import backward as bk
C=Counter()
def deny(fn,*args):
    try:fn(*args)
    except (Denied,UnicodeError,ValueError,zlib.error):
        C['expected_refusals']+=1
        return
    raise AssertionError('accepted invalid evidence')
def entry(ops,a,b,header=None):
    groups=[s for s,r,m in ops]
    k=min((len(r)-len(r.lstrip(WHITE))for s,r,m in ops if r.strip(WHITE)and not(s+r).startswith(('---','+++'))),default=0)
    body=''.join(s+(r if(s+r).startswith(('---','+++'))else r[k:])+'\n'+(NO_LF+'\n' if m else '')for s,r,m in ops)
    n=len(units(a));q=len(units(b))
    if header is None:header=f'@@ -{int(n>0)},{n} +{int(q>0)},{q} @@\n' if n+q else ''
    patch='Index: example.txt\n'+'='*67+'\n--- example.txt\n+++ example.txt\n'+header+body
    return {'file':'example.txt','status':'modified','patch':patch,'additions':groups.count('+'),'deletions':groups.count('-')}
def whole(a,b):
    ops=[(s,r,m)for s,t in (('-',a),('+',b))for r,m in units(t)]
    return entry(ops,a,b)
def check(a,b,record=None):
    if record is None:record=whole(a,b)
    parts=parse(record)
    packet=capture(record,a,b)
    assert decode(packet,a)==b and decode(packet,b,True)==a
    hints,c=encode(parts,a,b)
    assert walk(parts,a,mode='one',hint=hints['forward'])==b
    assert walk(parts,b,reverse=True,mode='one',hint=hints['reverse'])==a
    assert wire(packet)-wire(record)-c['both_wire']==168
    C['bidirectional_pairs']+=1
    return packet
def cases():
    pool=['','\n','\n\n','plain\n','  x','\ty','  x  \n','\u2028A\n','\u2029A',
          '   👍\n','  e\u0301\n','\x85A\n','\u200bA','++item\n','--item\n','   ++item\n','   --item',
          '    \n ',' \t \n\n\t \t\n','x\n\ufeffy\n','\u2002a\n\n   b\n']
    for a,b in product(pool,repeat=2):check(a,b)
    rng=random.Random(2712202664)
    def make():
        return ''.join(rng.choice(pool)for _ in range(rng.randrange(13)))
    for _ in range(2500):check(make(),make())
    a='z\n    x\n    y\nz\n    rest'
    b='z\n    xx\n    y\nz\n    restored'
    h=entry([('-','    x',False),('+','    xx',False),(' ','    y',False)],a,b,'@@ -2,2 +2,2 @@\n')
    h['patch']+='@@ -5 +5 @@\n-rest\n'+NO_LF+'\n+restored\n'+NO_LF+'\n'
    h['additions']=h['deletions']=2
    packet=check(a,b,h)
    for key,value in [('before','a'*64),('after','b'*64),('restore',1),('restore',[4,[[1,'bad']]]),
                      ('restore',[4,[[1,' '],[1,' ']]]),('restore',[4,[[4,' ']]]),('restore',True),
                      ('v',2),('v',True),('unknown',1)]:
        deny(decode,{**packet,key:value},a)
    for key,v in [('patch',h['patch'].replace(' rest',' wrong')),('patch',h['patch'].replace('x','q')),
                  ('patch',h['patch'].replace('@@ -2','@@ -1')),('patch',h['patch'].replace(NO_LF+'\n','')),
                  ('patch',h['patch'].replace(' y',' u')),('status','deleted'),('deletions',True)]:
        if h[key]!=v:deny(capture,{**h,key:v},a,b)
    # An unchanged last gap cannot silently acquire a line terminator.
    gap=entry([('+','y',False)],'x','x\ny\n','@@ -1,0 +2 @@\n')
    assert not matches(parse(gap),'x','x\ny\n')
    deny(capture,gap,'x','x\ny\n')
    check('x\n','x\ny\n',gap)
    # Same display, same old text, different new texts.
    a=' OLD\n';b=' NEW\n';c='\tNEW\n'
    assert b!=c and whole(a,b)==whole(a,c)
    x=check(a,b);y=check(a,c)
    deny(decode,{**x,'after':y['after']},a)
    # A literal current value cannot prove it was the recorded postimage.
    p=check('same\n','past\n')
    deny(decode,p,'present\n',True)
    from symbolic import swapped
    from context_changes import Chunk
    for n in range(5):
        ops=[Chunk(ops=[('-','\ufeff'*n+' old'),('+','  new')])]
        assert swapped('\ufeff'*n+'  new\n',ops)==' old\n'
        C['bom_cases']+=1
    for text in ('bad\r\n','\ufeffbom','x\0b'):deny(capture,whole(text,'x'),text,'x')
    # A valid record can preserve the historical original and have the wrong supplied new file.
    h=entry([('-','a',False),('+','b',False)],'a\n','b\n')
    pair=('a\n','b\n');returned=(pair[0],'b\nlater\n')
    assert returned[0]==pair[0] and returned!=pair and not matches(parse(h),*returned)
    deny(capture,h,*returned)
def graphs():
    # Multiple branches, a recurrence, a cycle, a self-loop, repeated edges and a separate component.
    pairs=[('a','b'),('c','d'),('b','b'),('f','b'),('b','a'),('e','f'),('d','c'),('a','b')]
    ps=[check(a,b)for a,b in pairs]
    assert len(list(components(ps)))==2
    assert recover(ps,[])=={} and recover(ps,['missing'])=={}
    q=recover(ps,['b'])
    assert set(q)=={0,2,3,4,5,7} and all(pairs[k]==v for k,v in q.items())
    assert recover(ps,['a','d'])==dict(enumerate(pairs))
    assert chain(ps,'b')=={7:('a','b')}
    deny(recover,ps,['b'],0)
    invalid=deepcopy(ps);invalid[1]['record']['status']='other'
    assert recover(invalid,['b'])==q
    deny(recover,invalid,['a','c'])
    # Only the positional walk can start in this series. Reconstruct the first
    # pair after the second operation undoes a local change on a different tail.
    def two(x,y,tail):
        a=x+'\n'+tail;b=y+'\n'+tail
        rec=entry([('-',x,False),('+',y,False)],a,b,'@@ -1 +1 @@\n')
        return check(a,b,rec)
    packets=[two('a','b','early'),two('b','c','late')]
    assert recover(packets,['c\nearly'])=={}
    assert with_positions(packets,'c\nearly')=={0:('a\nearly','b\nearly')}
    assert process('recover',dict(packets=packets,anchors=['c\nearly']),propose=True)['reconstructed']==[0]
    for z in ['\u00a0X\n','    Y\n','\tZ\n']:
        packet=check(z,'  replaced\n')
        q=parse(packet['record'])
        assert walk(q,'  replaced\n',mode='positions',reverse=True,hint=minus_hint(q,packet['restore']))==z
    # Independent closure by repeated scanning on every graph with four vertices.
    edges=[(a,b)for a in 'wxyz'for b in 'wxyz'if a<b]
    inputs=[capture(whole(a,b),a,b)for a,b in edges]
    for mask in range(64):
        sel=[j for j in range(6)if mask>>j&1]
        for start in range(16):
            anchors=[v for j,v in enumerate('wxyz')if start>>j&1]
            known=set(anchors)
            for _ in range(4):
                for j in sel:
                    u,v=edges[j]
                    if u in known or v in known:known.update((u,v))
            ref={i:edges[j]for i,j in enumerate(sel)if edges[j][0]in known}
            assert recover([inputs[j]for j in sel],anchors)==ref
            C['graph_cases']+=1
def storage():
    rng=random.Random(221204)
    words=['x','  a\n',' 🧩\n','\tA\n',' y','++z\n','','\n','   \n','☂','☃','q\nx\n']
    for i in range(48):
        states=[rng.choice(words)for _ in range(rng.randrange(2,12))]
        pairs=list(zip(states,states[1:]))
        if i%2:pairs.insert(0,('before','gap\n'))
        last=states[-1]if i%3 else 'unrelated\n'
        triples=[(whole(a,b),a,b)for a,b in pairs]
        assert ar.evaluate(triples,last)['files']==len(pairs)
        assert bk.audit(triples,last)['files']==len(pairs)
        C['archive_series']+=1
    triples=[(whole(a,b),a,b)for a,b in [('☂','☃'),('  A\n','    b\n')]]
    ps=[capture(e,a,b)for e,a,b in triples];recs=[e for e,a,b in triples]
    for encode,fn in [(ar.streaming(triples),ar.replay),(ar.catalog(ps,[(a,b)for _,a,b in triples],None),ar.indexed),
                      (bk.backward(triples),bk.unwind)]:
        for n in range(len(encode)):deny(fn,encode[:n],recs)
        deny(fn,encode+b'x',recs)
        tamper=bytearray(encode);tamper[7]^=1
        deny(fn,bytes(tamper),recs)
    deny(ar.Reader(b'\x81\x00').num)
    deny(ar.expand,ar.shrink(b'valid')+b'unexpected')
    deny(ar.expand,ar.shrink(b'valid')[:-2])
    deny(ar.unbridge,ar.Reader(b'S\x05\x05\x04abcd'),b'short')
    for _ in range(400):
        seed=rng.choice(words).encode()
        values=[b''.join(rng.choice(words).encode()for _ in range(rng.randrange(8)))for _ in range(rng.randrange(12))]
        assert bk.rowunpack(bk.rowpack(values,seed),len(values),seed)==values
        C['dictionary_cases']+=1
def command():
    sample=json.loads((HERE/'sample.json').read_bytes())
    series=json.loads((HERE/'example.json').read_bytes())
    net=json.loads((HERE/'net.json').read_bytes())
    def cli(mode,v,expected=0,full=False):
        args=[sys.executable,'-ISB',str(HERE/'check.py'),mode]
        if full:args.append('--include-content')
        r=subprocess.run(args,input=v if isinstance(v,bytes)else json.dumps(v).encode(),capture_output=True,timeout=15)
        assert r.returncode==expected and r.stderr==b''
        if expected:assert b'example.txt'not in r.stdout and b'private_input'not in r.stdout
        C['cli_checks']+=1
        return json.loads(r.stdout)
    private=cli('capture',sample,0,True)
    assert private==series['packets'][0]
    assert 'record'not in cli('capture',sample)
    assert cli('forward',dict(packet=private,source=sample['before']),0,True)['text']==sample['after']
    assert cli('reverse',dict(packet=private,source=sample['after']),0,True)['text']==sample['before']
    assert 'text'not in cli('reverse',dict(packet=private,source=sample['after']))
    assert cli('recover',series)['withheld']==[1]
    assert cli('recover',series,0,True)['pairs'][0]['after']==sample['after']
    assert cli('net',net)['excess_rows']==2
    bad=deepcopy(series);bad['packets'][0]['record']['file']='another'
    cli('recover',bad,2)
    cli('capture',b'{"record":null,"record":"private_input"}',2)
    cli('capture',b'\xff',2);cli('capture',b'{}',2)
    cli('forward',dict(packet=private,source='private_input'),2)
    bad=deepcopy(sample);bad['record']['patch']='any'
    cli('capture',bad,2)
if __name__=='__main__':
    assert __debug__
    cases();graphs();storage();command()
    print(json.dumps(C,sort_keys=True,indent=2))
