"""Alternative formats for a single authorized version series, supplied in memory only."""
from collections import Counter
from archive import (Reader,expect,bridge,unbridge,proof,identify,capture,decode,shrink,natural,
                     field,header,open_header,LIMIT)
def backward(triples,last=None,*,reuse_display=True):
    previous=last.encode()if last is not None else b''
    out=[header(b'B' if reuse_display else b'A',len(triples))]
    for entry,a,b in reversed(triples):
        if reuse_display:out.append(proof(capture(entry,a,b)))
        out.append(bridge(previous,b.encode(),'splice'))
        if not reuse_display:out.append(bridge(b.encode(),a.encode(),'splice'))
        previous=a.encode()
    return b''.join(out)
def unwind(data,records,last=None):
    r=Reader(data);k=open_header(r,len(records));expect(k in (b'A',b'B'))
    previous=last.encode()if last is not None else b''
    out=[]
    for e in reversed(records):
        if k==b'B':f=identify(r,e)
        after=unbridge(r,previous)
        if k==b'B':before=decode(f,after.decode(),True).encode()
        else:before=unbridge(r,after)
        out.append((before.decode(),after.decode()))
        previous=before
    r.finish()
    return list(reversed(out))

def split(v):
    if not v:return []
    rows=v.split(b'\n')
    return [t+b'\n'for t in rows[:-1]]+([rows[-1]]if rows[-1]else [])
def rowpack(values,seed=b''):
    """Generic delta. The initial dictionary is seeded by the exact supplied file, if present.
    A zero is a new row, an odd integer is a prior one, an even integer is a run.
    First appearance introduces one ID. Matching runs reference only existing IDs.
    """
    out=[header(b'R',len(values))]
    ids={}
    for r in split(seed):ids.setdefault(r,len(ids)+1)
    prev=seed
    for text in values:
        if text==prev:out.append(natural(0));continue
        rows=split(text)
        out.append(natural(1+len(rows)))
        i=0
        while i<len(rows):
            x=rows[i]
            code=ids.get(x)
            if code is None:
                ids[x]=len(ids)+1
                out.append(b'\0'+field(x))
                i+=1
            else:
                j=i+1
                while j<len(rows)and ids.get(rows[j])==code+j-i:j+=1
                if j==i+1:out.append(natural(2*code-1))
                else:out.append(natural(2*code)+natural(j-i-2))
                i=j
        prev=text
    return b''.join(out)
def rowunpack(data,n,seed=b''):
    r=Reader(data);expect(open_header(r,n)==b'R')
    codes=list(dict.fromkeys(split(seed)))
    out=[];prev=seed
    for _ in range(n):
        need=r.num()
        if not need:out.append(prev);continue
        need-=1;raw=bytearray()
        while need:
            ident=r.num()
            if not ident:
                x=r.field()
                expect(x and b'\n' not in x[:-1])
                codes.append(x)
                raw.extend(x);need-=1
            else:
                start=(ident-1)//2
                size=1 if ident%2 else 2+r.num()
                expect(size<=need and start+size<=len(codes))
                for x in codes[start:start+size]:raw.extend(x)
                need-=size
            expect(len(raw)<=LIMIT)
        prev=bytes(raw);out.append(prev)
    r.finish()
    return out

def audit(triples,end):
    out=Counter(paths=1,files=len(triples),terminal_gap=int(triples[-1][2]!=end))
    records=[e for e,a,b in triples]
    pairs=[(a,b)for e,a,b in triples]
    def record(label,z):
        out[label]=len(z);out[label+'_z']=len(shrink(z))
    for mode,seed in [('final_',end),('none_',None)]:
        for name,reuse in [('verified',True),('generic',False)]:
            blob=backward(triples,seed,reuse_display=reuse)
            assert unwind(blob,records,seed)==pairs
            record(mode+name,blob)
        vals=[x.encode()for a,b in reversed(pairs)for x in (b,a)]
        ref=seed.encode()if seed is not None else b''
        z=rowpack(vals,ref)
        assert rowunpack(z,len(vals),ref)==vals
        record(mode+'rows',z)
        if seed is None:
            z=rowpack(list(reversed(vals)),ref)
            assert rowunpack(z,len(vals),ref)==list(reversed(vals))
            record('forward_rows',z)
    return out
