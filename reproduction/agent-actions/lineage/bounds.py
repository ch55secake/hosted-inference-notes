"""Possible starts of a *promised* unchanged span with known edit-count bounds.

The caller supplies sequences of exact row labels, a zero-based start, length
and counts, including any intervening operations. This does not establish
that the promise or the metadata is true. Never authorizes a write.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from correspond import Refusal,require,number
MAX_SIZE=20_000
MAX_PRODUCT=80_000_000

def prefix_lengths(x,y):
    # Allison and Dix (1986), bit vector of LCS length increases along y.
    masks={}
    for i,v in enumerate(y):masks[v]=masks.get(v,0)|(1<<i)
    mask=0
    for ch in x:
        either=mask|masks.get(ch,0)
        mask=either & ~(either-((mask<<1)|1))
    values=[0];bs=mask.to_bytes((len(y)+7)//8,byteorder='little')
    for j in range(len(y)):values.append(values[-1]+((bs[j//8]>>(j%8))&1))
    return values

def starts(x,y):
    if not x:yield from range(1+len(y));return
    failure=[0]*len(x);matched=0
    for i in range(1,len(x)):
        while matched and x[i]!=x[matched]:matched=failure[matched-1]
        if x[i]==x[matched]:matched+=1
        failure[i]=matched
    matched=0
    for i,v in enumerate(y):
        while matched and v!=x[matched]:matched=failure[matched-1]
        if v==x[matched]:
            matched+=1
            if matched==len(x):
                yield i+1-matched
                matched=failure[matched-1]

@dataclass(frozen=True,slots=True)
class Options:
    m:int
    n:int
    span:int
    # Each triple contains location, minimum deletions and minimum insertions.
    costs:tuple
    def possible(self,deletions,insertions,*,exact=False):
        require(all(type(a)is int and a>=0 for a in [deletions,insertions])and type(exact)is bool)
        if exact and (deletions>self.n-self.span or insertions>self.m-self.span or
                      self.n-deletions!=self.m-insertions):return ()
        return tuple(j for j,d,i in self.costs if d<=deletions and i<=insertions)

def targets(x,y,p,k,*,margin=0):
    n=len(x);m=len(y)
    require(n<=MAX_SIZE and m<=MAX_SIZE and max(n,m)*m<=MAX_PRODUCT,'size')
    require(all(type(v)is int and v>=0 for v in (p,k,margin))and p+k<=n)
    a=max(0,p-margin);b=min(n,p+k+margin);w=b-a
    x,y=number(x,y)
    pos=tuple(starts(x[a:b],y))
    if not pos:return Options(m,n,w,())
    pref=prefix_lengths(x[:a],y)
    suff=prefix_lengths(x[b:][::-1],y[::-1])
    values=[]
    for j in pos:
        keep=pref[j]+w+suff[m-j-w]
        values.append((j+(p-a),n-keep,m-keep))
    return Options(m,n,w,tuple(values))
