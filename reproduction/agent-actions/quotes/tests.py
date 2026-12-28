"""Check round trips and an independent line expander, without a patch engine."""
from collections import Counter
from pathlib import Path
import json,random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from quoted import Policy,Book,Decline,compress,expand

def separate(code,log):
    out=[];path=None
    for line in code.split('\n'):
        if line[:1]=='&':
            path=log[int(line[1:])][0]
            out.append('*** Update File: '+path)
        elif line[:1]=='#':
            expr=line[2:]
            if '/'in expr:ident,expr=expr.split('/');key=int(ident)
            else:key=max(k for k,v in log.items() if v[0]==path)
            fname,offset,x=log[key]
            assert fname==path
            i,_,j=expr.partition('-')
            assert offset<=int(i)<=int(j or i)<offset+len(x)
            out.extend(line[1]+x[t-offset]for t in range(int(i),1+int(j or i)))
        else:
            if line.startswith('*** Update File: '):path=line[len('*** Update File: '):]
            out.append(line)
    return '\n'.join(out)

def suite():
    s=random.Random(531);z=Counter();path='lib/one.py'
    book=Book()
    old=book.add(path,b'a',3,['long enough for a quotation','*** End Patch','a'])
    y=book.add('b',b'b',3,['x'])
    def doc(change):return '*** Begin Patch\n*** Update File: '+path+'\n@@\n'+change+'\n*** End Patch'
    assert expand(book,doc('#-1/3-4'))==doc('-long enough for a quotation\n-*** End Patch')
    def decline(f,*a):
        try:f(*a)
        except Decline:z['rejected']+=1
        else:raise AssertionError()
    for v in ['#-0/3','#-1/03','#-1/2','#-1/4-3','#-1/4-6','#-1/4-999999999','#-2/3','#-3/4','#-1/3\n#-4/5',
              '#+1/3','#%1/3','#-3','#-1/3 ','#-1/3\r','&2','#-1/3\t','&1x','*** End Patch']:
        decline(expand,book,doc(v))
    decline(book.add,path,b'x',0,['ok'])
    decline(book.add,path,b'x',1,['bad\nbad'])
    decline(book.add,path,b'x',True,['ok'])
    decline(expand,book,doc('#-1/3'),Policy(current=True),{path:b'c'})
    book.add(path,b'c',1,['one'])
    decline(expand,book,doc('#-1/3'),Policy(latest=True))
    for _ in range(128):book.add('c',b'a',456,['a'])
    decline(expand,book,doc('#-1/3'))
    v=Book();v.add(path,b'01',1,['z'*50000]*10)
    decline(expand,v,doc('\n'.join(['#-1/1-10']*5)))
    for ix in range(800):
        a=Book();log={}
        words=['','\t','  ','\u2028', 'é','e\u0301','😀','@@','-x','+y','*** End Patch','&2','#-2/3',
               'def example(value, state, *, fresh=False):','    return value + state']
        for j in range(1+s.randrange(4)):
            rows=[s.choice(words)for _ in range(s.randrange(1,30))]
            lo=s.randint(1,99999);idx=a.add(path,bytes([j]),lo,rows)
            log[idx]=(path,lo,rows)
        change=[]
        for i in range(s.randint(1,5)):
            _,_,x=s.choice(list(log.values()))
            for role in ' -+':
                b=s.randrange(len(x));e=s.randrange(b+1,len(x)+1)
                change.extend(role+t for t in x[b:e])
        patch=doc('\n'.join(change))+s.choice(['','\n'])
        versions={path:bytes([j])}
        for strategy in (Policy(),Policy(roles='-'),Policy(roles=' +-'),Policy(single=True),
                        Policy(minimum=2),Policy(current=True),Policy(latest=True,implicit=True,current=True),
                        Policy(header=True)):
            code,stats=compress(a,patch,len,strategy,versions)
            assert separate(code,log)==patch
            z['paired']+=1;z.update(stats)
    return z

if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
