"""Offline codec tests. No tool execution or filesystem operations using input data."""
from pathlib import Path
from itertools import product
from collections import Counter
import json,sys,random,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from calls import (encode,decode,Unsupported,check,validate,dump,binary,load,INTEGER,
    MAX_STRING,MAX_CALLS,LIMIT,compact_estimate,estimate)
def fingerprints(xs):
    return [(k,sorted((a,type(b).__name__,b)for a,b in d.items()))for k,d in xs]

def tests():
    words=['a','/x/y.z','🚴🏽',r'ret"urn\ \r','\t','\n','r1:1 f','s hello','a\ns unseen','a\r\nb','e\u0301','../../a', '  ','],"s other"','</q>']
    sampler=random.Random(89852)
    examples=[]
    for key,arg,opt in [('shell','command',dict(workdir='a',timeout=200,background=False)),
                        ('read','path',dict(offset=1,limit=INTEGER)),
                        ('grep','pattern',dict(path='b',limit=10,include='**.go')),
                        ('glob','pattern',dict(path='c',limit=46))]:
        for subset in product((False,True),repeat=len(opt)):
            for w in words:
                d={a:v for (a,v),yes in zip(opt.items(),subset)if yes}
                d[arg]=w
                if 'background'in d:d['background']=sampler.choice([True,False])
                examples.append((key,d))
    c=Counter(examples=len(examples))
    batches=[[x,y]for x in examples for y in [sampler.choice(examples)]]
    batches+=[sampler.choices(examples,k=sampler.randint(2,32))for _ in range(2000)]
    for xs in batches:
        c['groups']+=1;c['calls']+=len(xs)
        for mode in ('named','positional','short'):
            coded=encode(xs,mode)
            raw=binary(dump(coded))
            out=decode(load(raw),mode)
            assert fingerprints(xs)==fingerprints(out)
            assert encode(out,mode)==coded
            c['checks']+=1
    def deny(f,*args):
        try:f(*args)
        except Unsupported:c['rejected']+=1
        else:raise AssertionError()
    for s in [b'',b'{"p": 0, "p": 0}',b'{"q":1e-9}',b'{"q":NaN}',b'0'*300000,b'\xff',b'['*5000]:deny(load,s)
    for x in [[],None,1,True,{'q':[]},{'q':['r a','s b'],'also':1},{'q':['r a']},{'q':'s x'}]:deny(decode,x)
    for v in ['','s','s ','S abc','rm file','r01 name','r0 name','r  a\0','r:2 a','r1:0 a','r-3 a','s \ud800','r '+'a'*(MAX_STRING+1),
              ['r','a'],['s','z'],['f','x',None],['g','x',None,True],['s','x','y',4,0],['s','x',None,9,False,1],
              ['f',3],['s','a','b',False],['s',None],['p','a'],['g','a',None,INTEGER+1],['r',{'cmd':'a'}],['z'],[None],None,False,{},1,[]]:
        deny(decode,{'q':['r a',v]})
    for v in [['read',dict(path='z',limit=1.0)],['read',dict(path='z',offset=0)],['shell',dict(command='b',extra=True)],
              ['shell',dict(command='b',timeout=-1)],['shell',dict(command='a',background=0)],['read',dict(path='')],['patch',{}],[],['s']]:
        deny(encode,[examples[0],v])
    deny(encode,[examples[0]]*(MAX_CALLS+1))
    deny(encode,[('read',{'path':'x'*MAX_STRING})]*4)
    sample=[('read',dict(path='lib/units.rs',offset=10,limit=5)),('grep',dict(pattern='unit',limit=20))]
    for mode,z in [('encode',sample),('expand',encode(sample)),('expand',{'q':['r a','r0 b']})]:
        proc=subprocess.run([sys.executable,'-ISB',str(Path(__file__).with_name('calls.py')),mode],
                        input=binary(dump(z)),capture_output=True,timeout=15)
        if z==sample:assert proc.returncode==0 and load(proc.stdout)==encode(sample)
        elif z==encode(sample):assert proc.returncode==0 and fingerprints(load(proc.stdout))==fingerprints(sample)
        else:assert proc.returncode==2 and not proc.stdout
        c['cli']+=1
    return c
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(tests(),sort_keys=True))
