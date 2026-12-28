"""Exact read quotations for a restricted LF patch. No paths are ever opened.

This is a data transform, not a patch parser or a tool. A caller must bind a
book to a session, authority domain, location, epoch and request, and hand the
reconstructed bytes to the ordinary parser, permissions and application path.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict,OrderedDict,Counter
import re
MAX=2_000_000
HISTORY=128
CAP=8*1024*1024
WORK=2_000_000
DIGITS=r'[1-9][0-9]{0,8}'
HEADER=re.compile(r'\*\*\* (Add|Delete|Update) File: (.+)')
HANDLE=re.compile(r'&('+DIGITS+r')')
REFERENCE=re.compile(r'#([ +\-])(?:('+DIGITS+r')/)?('+DIGITS+r')(?:-('+DIGITS+r'))?')
def clean(s):return type(s)is str and not any(x in s for x in ('\0','\r','\n'))
class Decline(ValueError):pass
def require(ok):
    if not ok:raise Decline('unsupported')
def bytesize(s):
    try:return len(s.encode('utf-8'))
    except UnicodeError:raise Decline('unsupported')from None
def document(s):
    require(type(s)is str and 0<bytesize(s)<=MAX and '\0' not in s and '\r'not in s)
    v=s.split('\n')
    require(len(v)<=100000 and v[0]=='*** Begin Patch' and v[-1-(v[-1]=='')]=='*** End Patch')
    require(v.count('*** Begin Patch')==1 and v.count('*** End Patch')==1)
    return v

@dataclass(frozen=True,slots=True,repr=False)
class Display:
    id:int
    path:str
    version:bytes
    first:int
    lines:tuple[str,...]
    size:int

class Book:
    def __init__(self):
        self.items=OrderedDict()
        self.last=0
        self.size=0
    def add(self,path,version,first,lines):
        require(clean(path)and 1<=bytesize(path)<=1024)
        require(type(version)is bytes and 1<=len(version)<=128)
        require(type(lines)in (tuple,list)and 1<=len(lines)<=100000 and all(map(clean,lines)))
        require(type(first)is int and first>0 and first+len(lines)<=1_000_000_000)
        size=sum(bytesize(x)+1 for x in lines)+bytesize(path)
        require(size<=MAX and self.last<999999999)
        self.last+=1
        v=Display(self.last,path,version,first,tuple(lines),size)
        self.items[self.last]=v;self.size+=size
        while len(self.items)>HISTORY or self.size>CAP:self.size-=self.items.popitem(False)[1].size
        return self.last
    def get(self,i):
        require(type(i)is int and i in self.items)
        return self.items[i]
    def latest(self,path):
        for v in reversed(self.items.values()):
            if v.path==path:return v
        raise Decline('no view')

@dataclass(frozen=True,slots=True)
class Policy:
    roles:str=' -'
    minimum:int=1
    single:bool=False
    latest:bool=False
    current:bool=False
    implicit:bool=False
    header:bool=False
    def __post_init__(self):
        require(not self.implicit or self.latest)
        require(self.minimum in (1,2) and set(self.roles)<=set(' +-'))

def expand(book,code,policy=Policy(),versions=None):
    """No partial results. Only a literal sign and complete earlier rows may be emitted."""
    lines=document(code)
    body=[];total=0;active=None;used=False
    def emit(v):
        nonlocal total
        total+=bytesize(v)+int(bool(body))
        require(total<=MAX and len(body)<100000)
        body.append(v)
    for i,line in enumerate(lines):
        if line.startswith('&'):
            h=HANDLE.fullmatch(line)
            require(policy.header and h)
            ref=book.get(int(h[1]))
            if policy.current:require(versions is not None and versions.get(ref.path)==ref.version)
            if policy.latest:require(book.latest(ref.path)==ref)
            line='*** Update File: '+ref.path
        if line.startswith('*** '):
            h=HEADER.fullmatch(line)
            if h:
                used=True
                active=h[2]if h[1]=='Update'else None
            elif line=='*** End of File':
                require(active is not None)
            elif line=='*** End Patch':active=None
            else:require(i==0)
        if not line.startswith('#'):
            emit(line);continue
        q=REFERENCE.fullmatch(line)
        require(active is not None and q and q[1]in policy.roles)
        sign=q[1];tag=q[2];start=int(q[3]);last=int(q[4] or start)
        require((tag is None)==policy.implicit)
        v=book.get(int(tag))if tag else book.latest(active)
        require(v.path==active and v.first<=start<=last<v.first+len(v.lines))
        require(last-start+1>=policy.minimum and (not policy.single or start==last))
        if policy.latest:require(book.latest(active)==v)
        if policy.current:require(versions is not None and v.version==versions.get(active))
        for j in range(start-v.first,last-v.first+1):emit(sign+v.lines[j])
    require(used)
    return '\n'.join(body)

def compress(book,text,count,policy=Policy(),versions=None):
    """Greedy exact contiguous matches, accepting only stand-alone shorter commands."""
    lines=document(text)
    require(not any(z.startswith(('#','&'))for z in lines))
    pos={};views={};active=None;out=[];p=0;c=Counter()
    def prepare(path):
        matches=defaultdict(list);headers=[]
        for v in reversed(book.items.values()):
            if v.path!=path:continue
            if not policy.current or (versions is not None and v.version==versions.get(path)):
                headers.append(v)
                for i,row in enumerate(v.lines):matches[row].append((v,i))
            if policy.latest:break
        pos[path]=matches;views[path]=headers
    while p<len(lines):
        line=lines[p]
        h=HEADER.fullmatch(line)
        if h:
            active=h[2]if h[1]=='Update'else None
            if active and active not in pos:prepare(active)
            if policy.header and active and views[active]:
                z='&'+str(views[active][0].id)
                if count(z+'\n')<count(line+'\n'):line=z;c['headers']+=1
        if not active or not line or line[0]not in policy.roles:
            out.append(line);p+=1;continue
        sign=line[0];best=0
        for v,i in pos[active].get(line[1:],()):
            c['work']+=1
            require(c['work']<=WORK)
            n=1
            while not policy.single and i+n<len(v.lines)and p+n<len(lines)and lines[p+n]==sign+v.lines[i+n]:
                n+=1;c['work']+=1
                require(c['work']<=WORK)
            if n>best:
                best=n;first=v.first+i;handle=v.id
            if policy.single:break
        if best>=policy.minimum:
            tag=''if policy.implicit else str(handle)+'/'
            z='#'+sign+tag+str(first)+('-'+str(first+best-1)if best>1 else '')
            old='\n'.join(lines[p:p+best])+'\n'
            if count(z+'\n')<count(old):
                out.append(z);p+=best
                c.update(quoted=best,quotes=1)
                c[{' ':'context','-':'deleted','+':'added'}[sign]]+=best
                continue
        out.append(line);p+=1
    coded='\n'.join(out)
    require(bytesize(coded)<=MAX)
    recovered=expand(book,coded,policy,versions)
    if recovered.encode()!=text.encode():raise AssertionError('reconstruction')
    return coded,c
