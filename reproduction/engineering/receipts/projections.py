"""Validate OpenCode's displayed single-file diff against both known texts.

No filenames are read. The report concerns arithmetic on one successful patch,
never the contents of a workspace. No imported client or diff library.
"""
from collections import Counter
from dataclasses import dataclass
import re
WHITE='\t\n\v\f\r \xa0\u1680'+''.join(chr(c)for c in range(0x2000,0x200B))+'\u2028\u2029\u202f\u205f\u3000\ufeff'
HUNK=re.compile(r'@@ -(\d{1,9})(?:,(\d{1,9}))? \+(\d{1,9})(?:,(\d{1,9}))? @@')
NO_LF='\\ No newline at end of file'
class Denied(Exception):pass
def expect(t):
    if not t:raise Denied()
@dataclass(frozen=True)
class Range:
    i:int
    j:int
    old:int
    new:int
    ops:tuple
def parse(v):
    expect(type(v)is dict and v.get('status')=='modified')
    for k in ('additions','deletions'):expect(type(v.get(k))is int and 0<=v[k]<=2_000_000)
    text=v.get('patch')
    expect(type(text)is str and len(text)<=8_000_000)
    lines=text.split('\n')
    if lines[-1]=='':lines.pop()
    expect(len(lines)>=4 and lines[0].startswith('Index: ')and lines[1]=='='*67)
    first=lines[0][7:]
    expect(first and lines[2]=='--- '+first and lines[3]=='+++ '+first)
    at=4;hunks=[];add=rem=0;lo=hi=0
    while at<len(lines):
        m=HUNK.fullmatch(lines[at]);expect(m)
        u,w,x,h=(int(v)if v is not None else 1 for v in m.groups())
        i=u-int(w>0);j=x-int(h>0)
        expect(w+h and i>=lo and j>=hi and i-lo==j-hi)
        at+=1;ops=[];a=b=0
        while at<len(lines) and not lines[at].startswith('@@ '):
            r=lines[at];at+=1
            expect(r and r[0]in ' +-')
            marker=at<len(lines)and lines[at]==NO_LF
            if marker:at+=1
            ops.append((r,marker))
            a+=r[0]!='+';b+=r[0]!='-'
            add+=r[0]=='+';rem+=r[0]=='-'
        expect((a,b)==(w,h))
        lo=i+w;hi=j+h
        hunks.append(Range(i,j,w,h,tuple(ops)))
    expect(add==v['additions']and rem==v['deletions'])
    return tuple(hunks)
def rows(text):
    xs=text.split('\n')
    if xs[-1]=='':xs.pop()
    return xs
def matches(hunks,before,after):
    """Recover every payload from the projected starts, then mirror trimDiff exactly."""
    old=rows(before);new=rows(after)
    i=j=0;proposed=[];actual=[]
    old_nl=before.endswith('\n');new_nl=after.endswith('\n')
    for h in hunks:
        if not (i<=h.i<=len(old)-h.old and j<=h.j<=len(new)-h.new):return False
        if old[i:h.i]!=new[j:h.j]:return False
        # An untouched gap must also preserve the terminator on its last row.
        if h.i>i and (h.i==len(old)and not old_nl)!=(h.j==len(new)and not new_nl):return False
        i,j=h.i,h.j
        for r,marker in h.ops:
            sign=r[0]
            if sign!='+':
                payload=old[i];i+=1
                if marker!=(i==len(old) and not old_nl):return False
            if sign!='-':
                if sign==' ' and payload!=new[j]:return False
                payload=new[j];j+=1
                if marker!=(j==len(new) and not new_nl):return False
            proposed.append(sign+payload)
            actual.append(r)
    if old[i:]!=new[j:]:return False
    if (old[i:] or not hunks) and old_nl!=new_nl:return False
    def trim(line):return not line.startswith(('+++','---'))
    margin=min((len(row)-len(row.lstrip(WHITE)) for l in proposed if trim(l)
                for row in [l[1:]]if row.strip(WHITE)),default=0)
    return [l[:1]+l[1+margin:] if margin and trim(l)else l for l in proposed]==actual

def metrics(entries):
    """Input must be the complete list for *one* aligned, update-only target."""
    expect(entries)
    counts=Counter(targets=1,operations=len(entries))
    counts['repeated']=int(len(entries)>1)
    for k in ('additions','deletions'):
        vs=[e[k]for e in entries]
        counts[k+'_all']=sum(vs)
        counts[k+'_first']=vs[0]
        counts[k+'_last']=vs[-1]
    for mode in ('first','last','all'):
        counts[mode]=counts['additions_'+mode]+counts['deletions_'+mode]
    counts['surplus']=counts['all']-counts['first']
    counts['surplus_positive']=int(counts['surplus']>0)
    counts['last_different']=int(any(entries[-1][k]!=entries[0][k]for k in ('additions','deletions')))
    counts['last_lower']=int(counts['last']<counts['first'])
    counts['last_higher']=int(counts['last']>counts['first'])
    return counts
