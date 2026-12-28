"""An independent implementation using one suffix frontier and two greedy paths."""
from pathlib import Path
import sys,random,json
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parent))
from correspond import Result,Refusal,MAX_PROBES,MAX_STATES,MAX_ROWS

def reverse_paths(x,y,*,limit=MAX_STATES,budget=MAX_PROBES):
    n=len(x);m=len(y)
    if max(n,m)>MAX_ROWS:raise Refusal('size')
    # Store the number of characters consumed on the old side, backwards,
    # indexed by counts of unmatched characters. Complete only one rectangle.
    probes=0
    def advance(a,b):
        nonlocal probes
        i=max(R.get((a-1,b),-1)+1,R.get((a,b-1),0))
        i=min(i,n,m+a-b)
        j=i+b-a
        while i<n and j<m:
            probes+=1
            if probes>budget:raise Refusal('probes')
            if x[n-i-1]!=y[m-j-1]:break
            i+=1;j+=1
        R[a,b]=i
    R={}
    a,b=max(n-m,0),max(m-n,0)
    for depth in range(min(n,m)+1):
        if (a+1)*(b+1)>limit:raise Refusal('states')
        if depth==0:
            for i in range(a+1):
                for j in range(b+1):advance(i,j)
        else:
            for j in range(b):advance(a,j)
            for i in range(a+1):advance(i,b)
        if R[a,b]==n:break
        a+=1;b+=1
    L=n-a
    assert R[a,b]==n and m-b==L and len(R)==(a+1)*(b+1)
    def path(order):
        i=j=0
        d=a;w=b;ds=[];ins=[]
        while i<n or j<m:
            k=i-a+d
            assert k==j-b+w
            for code in order:
                if code=='d'and d and R[d-1,w]>=n-i-1:
                    d-=1;i+=1;ds.append(k);break
                if code=='i'and w and R[d,w-1]>=n-i:
                    w-=1;j+=1;ins.append(k);break
                if code=='m'and i<n and j<m and k<L and x[i]==y[j]and R[d,w]>=n-i-1:
                    i+=1;j+=1;break
            else:raise AssertionError()
        return ds,ins
    d1,b2=path('dmi');d2,b1=path('imd')
    ds=tuple(zip(d1,d2,strict=True));ins=tuple(zip(b1,b2,strict=True))
    assert all(i<=j for i,j in ds+ins)
    # Independently merge the common pieces of the two paths.
    i=j=u=v=0
    spans=[]
    for rank in range(L):
        while i<a and d1[i]<=rank:i+=1
        while u<a and d2[u]<=rank:u+=1
        while j<b and b1[j]<=rank:j+=1
        while v<b and b2[v]<=rank:v+=1
        if i==u and j==v:
            left=rank+i;right=rank+j
            if spans and spans[-1][0]+spans[-1][2]==left and spans[-1][1]+spans[-1][2]==right:
                spans[-1][2]+=1
            else:spans.append([left,right,1])
    return Result(n,m,L,ds,ins,tuple(map(tuple,spans)),probes)

def agree(x,y,r=None):
    if r is None:
        from correspond import align
        r=align(x,y)
    v=reverse_paths(x,y)
    assert (v.matches,v.deletions,v.insertions,v.runs)==(r.matches,r.deletions,r.insertions,r.runs)
    return v.probes
def suite():
    counts={}
    for size,stop in [(2,6),(3,4)]:
        words=[word for n in range(stop+1)for word in product(range(size),repeat=n)]
        for x,y in product(words,repeat=2):agree(x,y)
        counts[str(size)]=len(words)**2
    s=random.Random(54322)
    for _ in range(2500):
        cardinality=s.choice([1,2,3,10,100,65536])
        x=tuple(s.randrange(cardinality)for i in range(s.randrange(91)))
        y=tuple(s.randrange(cardinality)for i in range(s.randrange(91)))
        agree(x,y)
    return counts|{'random':2500}
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
