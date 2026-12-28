"""Minimum literal context for a prescribed exact patch. No I/O, commands or filesystem edits.

Inputs are immutable LF row tuples, and supplied edits (zero-based start, number
of old lines, tuple of new lines) address the original snapshot, in order.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import NamedTuple
@dataclass(frozen=True,slots=True)
class Block:
    start:int
    end:int
    ops:tuple
    @property
    def width(self):return self.end-self.start
    @property
    def replacement(self):return tuple(v for sign,v in self.ops if sign!='-')

def group(rows,edits,join=6):
    """Retain +/- roles, including unchanged copies. Same grouping for every policy."""
    out=[];cursor=0;begin=None;ops=[]
    for i,m,added in edits:
        if not 0<=cursor<=i<=i+m<=len(rows)or (not m and not added):
            raise ValueError('invalid or overlapping edit')
        if begin is not None and i-cursor>join:
            out.append(Block(begin,cursor,tuple(ops)))
            begin=None
            ops=[]
        if begin is None:begin=i
        else:ops.extend((' ',x)for x in rows[cursor:i])
        ops.extend(('-',x)for x in rows[i:i+m])
        ops.extend(('+',x)for x in added)
        cursor=i+m
    if begin is None:raise ValueError('no edits')
    out.append(Block(begin,cursor,tuple(ops)))
    return tuple(out)

def gaps(rows,bs):
    return [bs[0].start,*(v.start-u.end for u,v in zip(bs,bs[1:])),len(rows)-bs[-1].end]

def ztable(pat,source):
    """Longest common prefix with pat at every source start, including the final gap."""
    if not pat:return [0]*(len(source)+1)
    text=tuple(pat)+(object(),)+tuple(source)
    z=[0]*len(text);i=j=0
    for pos in range(1,len(text)):
        if pos<j:z[pos]=min(z[pos-i],j-pos)
        while pos+z[pos]<len(text)and text[z[pos]]==text[pos+z[pos]]:z[pos]+=1
        if pos+z[pos]>j:i,j=pos,pos+z[pos]
    return z[len(pat)+1:]+[0]

def downward(table):
    """Minimum value over the upper-right quadrant, with empty values represented by infinity."""
    for i in range(len(table)-1,-1,-1):
        row=table[i]
        for j in range(len(row)-1,-1,-1):
            if i+1<len(table):row[j]=min(row[j],table[i+1][j])
            if j+1<len(row):row[j]=min(row[j],row[j+1])

def distances(rows,t,g,h,cap,global_scope=False):
    low=0 if global_scope else t.start-g
    high=len(rows) if global_scope else t.end+h
    scope=rows[low:high];size=len(scope)
    bmax=min(cap,g);amax=min(cap,h)
    left=ztable(rows[t.start-bmax:t.start][::-1],scope[::-1])
    right=ztable(rows[t.start:t.end+amax],scope)
    inf=len(rows)+1
    neg=[[inf]*(amax+1)for _ in range(bmax+1)]
    pos=[[inf]*(amax+1)for _ in range(bmax+1)]
    # Also include the gap at the end when the old core is empty.
    for j in range(size-t.width+1):
        d=low+j-t.start
        if d==0 or right[j]<t.width:continue
        u,v=left[size-j],right[j]-t.width
        a=neg if d<0 else pos
        a[u][v]=min(abs(d),a[u][v])
    downward(neg);downward(pos)
    return neg,pos

class State(NamedTuple):
    b:int
    a:int
    left:int
    right:int
    price:int

def layers(rows,bs,cap,independent=False):
    if type(cap)!=int or cap<0:raise ValueError('bad cap')
    weights=[0]
    for x in rows:weights.append(weights[-1]+len(x.encode('utf-8'))+2)
    g=gaps(rows,bs)
    if min(g)<0:raise ValueError('overlap')
    for k,t in enumerate(bs):
        pre,post=g[k],g[k+1]
        L,R=distances(rows,t,pre,post,cap,independent)
        layer=[]
        for b in range(min(pre,cap)+1):
            for a in range(min(post,cap)+1):
                if not t.width+b+a:continue
                if independent and min(L[b][a],R[b][a])<=len(rows):continue
                left=max(0,pre-b+1-L[b][a])
                right=max(0,post-a+1-R[b][a])
                if left>cap or right>cap or (not k and left)or (k==len(bs)-1 and right):continue
                price=weights[t.start]-weights[t.start-b]+weights[t.end+a]-weights[t.end]
                layer.append(State(b,a,left,right,price))
        yield layer

class Result(NamedTuple):
    price:int
    length:int
    padding:tuple

def optimize(rows,bs,cap=3,independent=False):
    """Prefix minima on the preceding requirement, suffix minima on actual padding.

    The state value breaks byte-cost ties by total padding rows, then layer order.
    For adjacent options x=(b,a,L,R), y=(b',a',L',R'), feasibility across
    this gap is given by a>=L', b'>=R and a+b'<=gap.
    """
    g=gaps(rows,bs);parents=[]
    prior=[State(0,0,0,0,0)]
    scores=[(0,0,0)]
    for k,options in enumerate(layers(rows,bs,cap,independent)):
        if not options:return None
        u=min(g[k],cap)
        table=[[None]*(u+1)for _ in range(u+1)]
        for i,x in enumerate(prior):
            val=scores[i]
            if val is None or x.right>u or x.a>u:continue
            current=table[x.right][x.a]
            if current is None or val<current:table[x.right][x.a]=val
        # First threshold on the earlier requirement. This must precede the
        # non-overlap mask because the latter depends on the next b exactly.
        for b in range(1,u+1):
            for a in range(u+1):
                old=table[b-1][a]
                if old is not None and (table[b][a] is None or old<table[b][a]):table[b][a]=old
        for b in range(u+1):
            best=None
            for a in range(u,-1,-1):
                cur=table[b][a]
                if b+a<=g[k] and cur is not None and (best is None or cur<best):best=cur
                table[b][a]=best
        scores=[];trace=[]
        for i,x in enumerate(options):
            pick=table[x.b][x.left] if x.left<=u else None
            scores.append(None if pick is None else (pick[0]+x.price,pick[1]+x.b+x.a,i))
            trace.append(None if pick is None else (pick[2],(x.b,x.a)))
        if not any(v is not None for v in scores):return None
        parents.append(trace)
        prior=options
    cost,n,i=min(v for v in scores if v is not None)
    path=[]
    for trace in reversed(parents):
        i,step=trace[i]
        path.append(step)
    return Result(cost,n,tuple(reversed(path)))

def uniform(rows,bs,width):
    if width<0:raise ValueError('bad width')
    g=gaps(rows,bs);v=[]
    for k,t in enumerate(bs):
        b=min(width,g[k]);a=min(width,g[k+1])
        if b+a+t.width==0:
            if g[k]:b=1
            elif g[k+1]:a=1
            else:return None
        if v and v[-1][1]+b>g[k]:return None
        v.append((b,a))
    return tuple(v)

def body(rows,t,b,a):
    return ([(' ',x)for x in rows[t.start-b:t.start]]+list(t.ops)
          +[(' ',x)for x in rows[t.end:t.end+a]])

def serialize(rows,bs,padding,label='unit.txt'):
    if not label or '\r'in label or '\n'in label:raise ValueError('bad label')
    lines=['*** Begin Patch','*** Update File: '+label]
    over=0
    for t,(b,a)in zip(bs,padding,strict=True):
        if min(b,a)<0 or t.start-b<over or t.end+a>len(rows)or b+a+t.width==0:
            raise ValueError('unusable layout')
        lines.append('@@')
        lines.extend(k+x for k,x in body(rows,t,b,a))
        over=t.end+a
    return '\n'.join([*lines,'*** End Patch',''])
