"""Exact row correspondences forced by every minimum insertion/deletion path.

A match concerns the entire supplied row including an optional LF terminator.
Always use actual versions. A match cannot certify historical identity, program
behavior, write authority or staleness of the version currently on disk.
No filename arguments, file application, network access or source text output.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import Counter
import json,sys
from hashlib import sha256

class Refusal(ValueError):pass
MAX_JSON=6*1024*1024
MAX_TEXT=2*1024*1024
MAX_ROWS=100_000
MAX_STATES=262144
MAX_PROBES=4194304

def require(value,reason='invalid'):
    if not value:raise Refusal(reason)
def parse_text(text):
    require(type(text)is str and not text.startswith('\ufeff') and not any(c in text for c in ('\0','\r')),'unsupported_text')
    require(len(text.encode('utf-8'))<=MAX_TEXT,'size')
    xs=text.split('\n')
    last=xs.pop()
    require(len(xs)+bool(last)<=MAX_ROWS,'size')
    return tuple([v+'\n'for v in xs]+([last]if last else []))
def number(left,right):
    # Intern whole rows by equality before running the numeric comparisons.
    codes={}
    def intern(x):
        return tuple(codes.setdefault(v,len(codes))for v in x)
    return intern(left),intern(right)

def mandatories(L,ds,ins):
    """Emit maximal consecutive triples in zero-based coordinates (old, new, length)."""
    # A deleted row's ordinal is fixed. Each pair indexes how many matches
    # can precede it, in the earliest and latest achievable case.
    def sweeping(windows):
        for lo,hi in windows:
            yield lo,1
            yield hi,-1
    # Only the two boundaries of the uncertain interval can change a rank.
    marks=Counter()
    for x,y in sweeping(ds):marks[x]+=y
    for x,y in sweeping(ins):marks[x]+=y
    marks[L]+=0
    runs=[]
    prior=uncertain=i=j=0
    for pos in sorted(marks):
        if pos>prior and uncertain==0:
            runs.append((prior+i,prior+j,pos-prior))
        uncertain+=marks[pos]
        while i<len(ds)and ds[i][1]<=pos:i+=1
        while j<len(ins)and ins[j][1]<=pos:j+=1
        prior=pos
    assert uncertain==0
    return tuple(runs)

@dataclass(slots=True,frozen=True)
class Result:
    old:int
    new:int
    matches:int
    deletions:tuple
    insertions:tuple
    runs:tuple
    probes:int
    @property
    def forced(self):return sum(length for _,_,length in self.runs)
    @property
    def cells(self):return (len(self.deletions)+1)*(len(self.insertions)+1)
    def pairs(self):
        return {a+i:b+i for a,b,size in self.runs for i in range(size)}
    def envelope(self):
        """Yield (old minimum, old maximum, new minimum, new maximum) by rank."""
        i=j=k=l=0
        d=self.deletions;z=self.insertions
        for rank in range(self.matches):
            while i<len(d)and d[i][1]<=rank:i+=1
            while j<len(d)and d[j][0]<=rank:j+=1
            while k<len(z)and z[k][1]<=rank:k+=1
            while l<len(z)and z[l][0]<=rank:l+=1
            yield rank+i,rank+j,rank+k,rank+l

def align(left,right,*,max_states=MAX_STATES,max_probes=MAX_PROBES):
    """Solve via two rectangles of furthest match counts, forward then backward.

    Compute all ordinal edit windows. No edit scripts or n-by-m table are
    enumerated. The state limit is per direction and the probe budget is shared.
    """
    n=len(left);m=len(right)
    require(max(n,m)<=MAX_ROWS,'size')
    require(max_states>=1+abs(n-m),'states')
    used=0
    left,right=number(left,right)
    def frontier(x,y):
        def cell(F,a,b):
            nonlocal used
            limit=min(n-a,m-b)
            k=min(limit,max(F[a-1][b] if a else 0,F[a][b-1] if b else 0))
            initial=k
            while k<limit and x[k+a]==y[k+b]:
                k+=1
            used+=k-initial+int(k<limit)
            require(used<=max_probes,'probes')
            F[a].append(k)
        return cell
    step=frontier(left,right)
    A=max(n-m,0);B=max(m-n,0)
    F=[[]for _ in range(A+1)]
    for a in range(A+1):
        for b in range(B+1):step(F,a,b)
    # At each extension only the last column and row are new. Rows can be empty.
    while F[A][B]<n-A:
        A+=1;B+=1
        require((A+1)*(B+1)<=max_states,'states')
        for a in range(A):step(F,a,B)
        F.append([])
        for b in range(B+1):step(F,A,b)
    L=n-A
    assert L==m-B and L==F[A][B]
    step=frontier(left[::-1],right[::-1])
    R=[[]for _ in range(A+1)]
    for a in range(A+1):
        for b in range(B+1):step(R,a,b)
    assert R[A][B]==L
    ds=[[L+1,-1]for _ in range(A)]
    ins=[[L+1,-1]for _ in range(B)]
    def record(cell,lo,hi):
        if lo<=hi:
            cell[0]=min(cell[0],lo)
            cell[1]=max(cell[1],hi)
    for a,line in enumerate(F):
        for b,hi in enumerate(line):
            if a<A:record(ds[a],L-R[A-a-1][B-b],hi)
            if b<B:record(ins[b],L-R[A-a][B-b-1],hi)
    for v in ds,ins:
        assert all(0<=lo<=hi<=L for lo,hi in v)
        assert all(i<=k and j<=l for (i,j),(k,l)in zip(v,v[1:]))
    ds=tuple(map(tuple,ds));ins=tuple(map(tuple,ins))
    runs=mandatories(L,ds,ins)
    assert all(left[x:x+z]==right[y:y+z] for x,y,z in runs)
    return Result(n,m,L,ds,ins,runs,used)

def unique(kv):
    d={}
    for k,v in kv:
        require(k not in d)
        d[k]=v
    return d
def reject(*args):raise Refusal('invalid')
def process(payload):
    require(len(payload)<=MAX_JSON,'size')
    info=json.loads(payload.decode('utf8'),object_pairs_hook=unique,parse_constant=reject,parse_float=reject)
    require(type(info)is dict and set(info)=={'old','new','old_sha256','new_sha256','queries'})
    old,new=(parse_text(info[k])for k in ('old','new'))
    for key in ('old','new'):
        require(info[key+'_sha256']==sha256(info[key].encode('utf8')).hexdigest(),'version_mismatch')
    queries=info['queries']
    require(type(queries)is list and 0<len(queries)<=1024)
    for q in queries:
        require(type(q)is list and len(q)==2 and all(type(x)is int for x in q)and 1<=q[0]<=q[1]<=len(old))
    r=align(old,new)
    import bisect
    starts=[x for x,y,z in r.runs]
    answers=[]
    for first,last in queries:
        i=bisect.bisect_right(starts,first-1)-1
        ans={'status':'unresolved'}
        if i>=0:
            x,y,z=r.runs[i]
            if last<=x+z:
                ans={'status':'forced_match','new':[first+y-x,last+y-x]}
        answers.append(ans)
    return dict(status='checked',old_rows=r.old,new_rows=r.new,minimum_edits=r.old+r.new-2*r.matches,
                matched=r.matches,forced=r.forced,queries=answers)
def main():
    try:
        require(__debug__ and len(sys.argv)==1)
        response=process(sys.stdin.buffer.read(MAX_JSON+1))
    except Refusal as e:
        print(json.dumps(dict(status='declined',reason=str(e))));return 2
    except (Exception,KeyboardInterrupt):
        print('{"status":"declined","reason":"invalid"}');return 2
    print(json.dumps(response,separators=(',',':')))
    return 0
if __name__=='__main__':sys.exit(main())
