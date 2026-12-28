"""Exact LF pages and a byte-bounded immutable buffer cache.

Assumes an external authoritative immutable version token, already authorized
for this request, location and path. A timestamp or file length cannot supply it.
No disk access. A caller with no version token must do an ordinary read.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import OrderedDict
CHUNK=256*1024
BODY=50*1024
COUNT=2000
class Unsupported(ValueError):pass
def check(b):
    if not b:raise Unsupported('unsupported')
@dataclass(frozen=True,slots=True,repr=False)
class Page:
    first:int
    rows:tuple
    next:int|None
    past:bool
    def display(self,path,offset):
        total=self.first+len(self.rows)-1
        head=f'Read file {path}, lines {self.first}-{total}'
        if self.past:
            noun='line'if total==1 else'lines'
            head+=f' (offset {offset} is past the end; the file has {total} {noun})'
        out=[head]+[f'{i}: {s}'for i,s in enumerate(self.rows,self.first)]
        if self.next is not None:out.append(f'[Output truncated. Continue reading with offset: {self.next}]')
        return '\n'.join(out)

def page(data,offset=None,limit=None):
    check(type(data)is bytes and 0<len(data)<=CHUNK and b'\0'not in data and b'\r'not in data and not data.startswith(b'\xef\xbb\xbf'))
    check((offset is None or type(offset)is int)and (limit is None or type(limit)is int and limit>0))
    try:text=data.decode('utf-8')
    except UnicodeError:raise Unsupported('unsupported')from None
    lines=text.split('\n')
    if lines[-1]=='':lines.pop()
    raw=data.split(b'\n')
    if not raw[-1]:raw.pop()
    check(max(map(len,raw))<=BODY)
    request=offset or 1;upper=min(limit or COUNT,COUNT)
    total=len(lines);tail=request>total
    if tail:
        first=max(1,total-min(limit or 100,100)+1)
        while len(b'\n'.join(raw[first-1:]))>BODY:first+=1
        return Page(first,tuple(lines[first-1:]),None,True)
    first=request if request>0 else max(1,total+1+request)
    j=first-1;size=0
    end=min(total,j+upper)
    while j<end:
        size+=len(raw[j])+int(j>first-1)
        if size>BODY:break
        j+=1
    return Page(first,tuple(lines[first-1:j]),j+1 if j<total else None,False)

class Buffers:
    """Cache payloads only. Observe earlier decisions only and commit a whole batch afterward."""
    def __init__(self,cap=1024*1024,single=False):
        check(type(cap)is int and 0<=cap<=128*1024*1024)
        self.cap=cap;self.single=single;self.values=OrderedDict()
        self.total=0;self.peak=0;self.evicted=0
    def peek(self,identity,revision):
        check(identity is not None and revision is not None)
        val=self.values.get(identity if self.single else (identity,revision))
        if val and val[0]==revision:return val[1]
        return None
    def finish(self,records):
        for identity,revision,data in records:
            check(identity is not None and revision is not None and type(data)is bytes and 0<len(data)<=CHUNK)
            key=identity if self.single else (identity,revision)
            if key in self.values:
                old,ref=self.values.pop(key)
                self.total-=len(ref)
                if old==revision:
                    check(data==ref)
                    data=ref
            if len(data)>self.cap:continue
            while self.total+len(data)>self.cap:
                _,(_,ref)=self.values.popitem(last=False)
                self.total-=len(ref);self.evicted+=1
            self.values[key]=(revision,data)
            self.total+=len(data);self.peak=max(self.peak,self.total)
            assert 0<=self.total<=self.cap
