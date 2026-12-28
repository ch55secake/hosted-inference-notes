"""Ordered private file response simulator. Requires Python 3.14+ with compression.zstd.

A fresh, authorized result is the source every time. No paths are opened.
The byte comparisons here use synchronized state inside each stream.
They do not model an HTTP cache token, frame authentication or multiplexing.
"""
from __future__ import annotations
from pathlib import Path
from collections import Counter,OrderedDict
import sys,struct
from compression import zstd
sys.path.insert(0,str(Path(__file__).resolve().parent))
from service import Page,check

MEM=1<<20
def compact(page):
    first=page.first;rows=page.rows
    check(page.next in (None,first+len(rows)))
    return struct.pack('>IHBB',first,len(rows),int(page.next is not None),int(page.past))+'\n'.join(rows).encode()
def restore(data):
    check(type(data)is bytes and len(data)>=8)
    first,length,more,past=struct.unpack_from('>IHBB',data)
    check(1<=length<=2000 and first>0 and more<2 and past<2)
    rows=tuple(data[8:].decode().split('\n'))
    check(len(rows)==length)
    return Page(first,rows,first+length if more else None,bool(past))

class Window:
    def __init__(self,cap=MEM):
        self.by=OrderedDict();self.size=0;self.cap=cap
    def get(self,key):return self.by.get(key)
    def put(self,key,v):
        if key in self.by:self.size-=len(self.by.pop(key))
        if len(v)>self.cap:return
        while self.size+len(v)>self.cap:self.size-=len(self.by.popitem(last=False)[1])
        self.by[key]=v;self.size+=len(v)
        assert 0<=self.size<=self.cap

class Stream:
    def __init__(self,level):
        par=zstd.CompressionParameter
        self.c=zstd.ZstdCompressor(options={par.window_log:20,par.compression_level:level})
        self.d=zstd.ZstdDecompressor()
    def pass_block(self,body):
        b=self.c.compress(body,mode=self.c.FLUSH_BLOCK)
        v=self.d.decompress(b)
        assert not self.d.eof and body==v
        return len(b)+4,v
    def close(self):
        rest=self.c.flush()
        assert self.d.decompress(rest)==b'' and self.d.eof and not self.d.unused_data
        return 4+len(rest)

def apply(encoded,prior):
    tag=encoded[:1];data=encoded[1:]
    if tag==b'=':
        check(prior is not None and not data)
        return prior
    if tag==b'0':return data
    if tag==b'z':return zstd.decompress(data)
    check(tag==b'd'and prior is not None)
    return zstd.decompress(data,zstd_dict=zstd.ZstdDict(prior,is_raw=True))

class Replay:
    def __init__(self,limit=MEM):
        self.before=Window(limit);self.after=Window(limit);self.stats=Counter()
        self.streams={k:Stream(level)for k,level in [('stream3',3),('stream9',9),('repeat_stream3',3)]}
    def add(self,path,body):
        check(type(body)is bytes and len(body)>0)
        a=self.before.get(path);b=self.after.get(path)
        assert a==b
        same=body==a
        z=zstd.compress(body,level=3)
        assert zstd.decompress(z)==body
        ind=min(b'0'+body,b'z'+z,key=len)
        relay=b'=' if same else ind
        custom=relay
        if a is not None and not same and len(a)>=8:
            coded=b'd'+zstd.compress(body,level=3,zstd_dict=zstd.ZstdDict(a,is_raw=True))
            custom=min(custom,coded,key=len)
        assert all(apply(t,b)==body for t in [ind,relay,custom])
        c=self.stats
        c.update(items=1,plain=len(body),framed=4+len(body),zstd3=4+len(z),independent=4+len(ind),
                 repeat=4+len(relay),dictionary=4+len(custom),has_prior=a is not None,
                 equal=same,equal_bytes=len(body)*same,backref=custom[:1]==b'd',
                 dictionary_with_key=4+len(custom)+32*(a is not None))
        for name,stream in self.streams.items():
            alt=name=='repeat_stream3'
            packet=(b'=' if same else b'0'+body)if alt else body
            cost,decoded=stream.pass_block(packet)
            restored=apply(decoded,b)if alt else decoded
            assert restored==body
            c[name]+=cost
        self.before.put(path,body);self.after.put(path,apply(custom,b))
        assert self.before.size==self.after.size
    def finish(self):
        self.stats['streams']+=1
        for name,stream in self.streams.items():self.stats[name]+=stream.close()
        return self.stats
