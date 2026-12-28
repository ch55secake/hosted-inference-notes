"""Single-target research formats. Caller supplies ordered display metadata separately.

Every in-memory archive produced here contains source or material that may reveal
it. Do not capture or retain it outside an approved scope. These byte strings
carry consistency information only. Original access controls remain required.
"""
from collections import Counter
import json,zlib
from projections import expect,Denied
from codec import digest,decode,capture
from trail import components,recover

MAGIC=b'ER1'
LIMIT=16*1024*1024

def natural(n):
    expect(type(n)is int and 0<=n<1<<35)
    out=bytearray()
    while n>=128:out.append(128|(n&127));n>>=7
    return bytes([*out,n])
def field(b):return natural(len(b))+b
def shrink(b):return zlib.compress(b,6)
def expand(b):
    d=zlib.decompressobj()
    out=d.decompress(b,LIMIT+1)
    expect(d.eof and not d.unused_data and not d.unconsumed_tail and len(out)<=LIMIT)
    return out
class Reader:
    def __init__(self,b):self.b=b;self.p=0
    def read(self,n):
        expect(0<=n<=LIMIT and n<=len(self.b)-self.p)
        out=self.b[self.p:self.p+n];self.p+=n
        return out
    def num(self):
        n=0
        for i in range(5):
            x=self.read(1)[0]
            n|=(x&127)<<(i*7)
            if x<128:
                expect(not i or x)
                return n
        raise Denied()
    def field(self):return self.read(self.num())
    def finish(self):expect(self.p==len(self.b))
def where(a,b):
    low=0;n=min(len(a),len(b))
    while low<n and a[low]==b[low]:low+=1
    high=0
    while high<n-low and a[-high-1]==b[-high-1]:high+=1
    return low,high
def bridge(a,b,policy):
    expect(policy in ('whole','splice','mix'))
    if a==b:return b'\0'
    choices=[b'W'+field(b)]
    if policy!='whole':
        i,j=where(a,b);payload=b[i:len(b)-j]
        cuts=natural(i)+natural(j)
        choices.append(b'S'+cuts+field(payload))
        if policy=='mix':
            choices.extend((b'Z'+field(shrink(b)),b'P'+cuts+field(shrink(payload))))
    return min(choices,key=len)
def unbridge(r,a):
    kind=r.read(1)
    if kind==b'\0':return a
    expect(kind in (b'W',b'S',b'Z',b'P'))
    i=j=0
    if kind in (b'S',b'P'):i=r.num();j=r.num()
    expect(i+j<=len(a))
    v=r.field()
    if kind in (b'Z',b'P'):v=expand(v)
    expect(i+j+len(v)<=LIMIT)
    return a[:i]+v+a[len(a)-j:]
def header(kind,n):return MAGIC+kind+natural(n)
def open_header(r,n):
    expect(r.read(3)==MAGIC)
    k=r.read(1)
    expect(r.num()==n)
    return k
def proof(p):
    raw=bytes.fromhex(p['before']+p['after'])
    hint=p.get('restore')
    return raw+field(b''if hint is None else json.dumps(hint,ensure_ascii=False,separators=(',',':')).encode())
def identify(r,entry):
    f={'v':1,'record':entry,'before':r.read(32).hex(),'after':r.read(32).hex()}
    hb=r.field()
    if hb:f['restore']=json.loads(hb.decode())
    return f
def streaming(triples,policy='splice'):
    """Write from left to right, with no end-of-session state or future information."""
    part=[header(b'T',len(triples))];previous=b''
    for e,a,b in triples:
        frame=capture(e,a,b)
        part.extend((proof(frame),bridge(previous,a.encode(),policy)))
        previous=b.encode()
    return b''.join(part)
def replay(raw,records):
    r=Reader(raw);expect(open_header(r,len(records))==b'T')
    out=[];previous=b''
    for e in records:
        packet=identify(r,e)
        start=unbridge(r,previous).decode()
        end=decode(packet,start)
        out.append((start,end))
        previous=end.encode()
    r.finish()
    return out
def catalog(frames,pairs,latest,*,compressed=False,earliest=False):
    values={}
    for a,b in pairs:
        for v in (a,b):values.setdefault(digest(v),v.encode())
    if compressed:values={k:shrink(v)for k,v in values.items()}
    rank={k:j for j,k in enumerate(values)}
    seed=None if latest is None else digest(latest)
    entries=[]
    for ids in components(frames):
        if seed in ids:continue
        if earliest:k=min(ids,key=lambda v:rank[v])
        else:k=min(ids,key=lambda v:(len(values[v]),rank[v]))
        entries.append(field(values[k]))
    return (header(b'Z'if compressed else b'G',len(frames))+b''.join(proof(f)for f in frames)
            +natural(len(entries))+b''.join(entries))
def indexed(raw,records,latest=None):
    r=Reader(raw)
    kind=open_header(r,len(records));expect(kind in (b'G',b'Z'))
    frames=[identify(r,e)for e in records]
    n=r.num();expect(n<=len(records))
    anchors=[]if latest is None else [latest]
    for _ in range(n):
        value=r.field()
        anchors.append((expand(value)if kind==b'Z'else value).decode())
    r.finish()
    recovered=recover(frames,anchors,byte_limit=1<<31)
    expect(len(recovered)==len(records))
    return [recovered[i]for i in range(len(records))]
def simple(values,method):
    # Compression controls without the endpoint cost. File order and grouping are common.
    out=[header(method,len(values))]
    last=b'';book={}
    for value in values:
        if method==b'F':out.append(field(value))
        elif method==b'Z':out.append(field(shrink(value)))
        elif method==b'D':
            if value in book:out.append(natural(book[value]))
            else:
                out.extend((natural(0),field(value)))
                book[value]=len(book)+1
        elif method in (b'S',b'M'):out.append(bridge(last,value,'splice'if method==b'S'else 'mix'))
        else:raise Denied()
        last=value
    return b''.join(out)
def unsimple(raw,size):
    r=Reader(raw)
    kind=open_header(r,size)
    book=[];out=[]
    for i in range(size):
        if kind==b'F':value=r.field()
        elif kind==b'Z':value=expand(r.field())
        elif kind==b'D':
            k=r.num();expect(k<=len(book))
            if k:value=book[k-1]
            else:value=r.field();book.append(value)
        elif kind in (b'S',b'M'):value=unbridge(r,out[-1]if i else b'')
        else:raise Denied()
        out.append(value)
    r.finish();return out
def evaluate(triples,last):
    c=Counter(files=len(triples),paths=1)
    parts=[capture(e,a,b)for e,a,b in triples]
    pairs=[(a,b)for _,a,b in triples]
    records=[e for e,a,b in triples]
    vals=[t.encode()for a,b in pairs for t in (a,b)]
    c['sha_pairs']=len(triples)*64
    c['proof_bytes']=sum(len(proof(f))for f in parts)
    c['text_bytes']=sum(map(len,vals))
    c['steps_with_gap']=sum(b!=x for (a,b),(x,y)in zip(pairs,pairs[1:]))
    def add(label,payload):
        compressed=shrink(payload)
        assert zlib.decompress(compressed)==payload
        c[label]+=len(payload);c[label+'_deflate']+=len(compressed)
    for key,method in [('plain',b'F'),('independent',b'Z'),('dedup',b'D'),('generic',b'S'),('generic_mix',b'M')]:
        raw=simple(vals,method)
        assert unsimple(raw,len(vals))==vals
        add(key,raw)
    for seed,mode in [(last,'final'),(None,'offline')]:
        for enc,first,suffix in [(False,False,'min'),(False,True,'first'),(True,False,'zip'),(True,True,'first_zip')]:
            encoded=catalog(parts,pairs,seed,compressed=enc,earliest=first)
            assert indexed(encoded,records,seed)==pairs
            add(mode+'_'+suffix,encoded)
    for policy in ('whole','splice','mix'):
        encoded=streaming(triples,policy)
        assert replay(encoded,records)==pairs
        add('stream_'+policy,encoded)
    assert c['stream_mix']<=c['stream_splice']<=c['stream_whole']
    for seed in ('final','offline'):
        assert c[seed+'_min']<=c[seed+'_first']and c[seed+'_zip']<=c[seed+'_first_zip']
    return c
