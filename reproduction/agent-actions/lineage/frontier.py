"""A second conditional placement implementation. Uses edit counts instead of LCS bitsets."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from correspond import number, require, MAX_ROWS, MAX_STATES, MAX_PROBES
from bounds import starts

def feasible(x,y,p,k,deletions,insertions,*,margin=0,exact=False):
    n,m = len(x),len(y)
    require(max(n,m)<=MAX_ROWS,'size')
    require(type(exact) is bool and all(type(v) is int and v>=0 for v in
            (p,k,deletions,insertions,margin)) and p+k<=n)
    begin,end = max(0,p-margin),min(n,p+k+margin)
    width = end-begin
    keep = max(n-deletions,m-insertions,width)
    if keep>min(n,m) or (exact and (n-deletions!=keep or m-insertions!=keep)):
        return ()
    x,y=number(x,y)
    at=set(starts(x[begin:end],y))
    if not at:return ()
    A,B=n-keep,m-keep
    require((A+1)*(B+1)<=MAX_STATES,'states')
    probes=0
    def frontier(left,right):
        nonlocal probes
        F=[]
        for d in range(A+1):
            line=[]
            for i in range(B+1):
                limit=min(n-d,m-i)
                h=min(limit,max(F[d-1][i] if d else 0,line[-1] if i else 0))
                while h<limit:
                    probes+=1
                    require(probes<=MAX_PROBES,'probes')
                    if left[d+h]!=right[i+h]:break
                    h+=1
                line.append(h)
            F.append(line)
        return F
    F=frontier(x,y)
    if F[A][B]<keep:return ()
    R=frontier(x[::-1],y[::-1])
    ans=set()
    for a in range(A+1):
        prefix=begin-a
        suffix=keep-width-prefix
        if prefix<0 or suffix<0:continue
        for b in range(B+1):
            j=prefix+b
            if j in at and prefix<=F[a][b] and suffix<=R[A-a][B-b]:
                ans.add(j+p-begin)
    return tuple(sorted(ans))
