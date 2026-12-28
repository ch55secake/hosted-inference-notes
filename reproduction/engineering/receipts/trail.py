"""Reconstruct a single target's update history from explicitly supplied, bound versions.

No filesystem or agent calls. One series of updates to a single stable target only.
The producer must define the target identity, operation sequence and access boundaries.
A digest checks consistency, not the identity of an untrusted producer.
"""
from collections import defaultdict,deque
import re
from codec import decode,digest,domain
from projections import expect,Denied
HEX=re.compile(r'[0-9a-f]{64}')
def endpoints(p):
    expect(type(p)is dict and p.get('v')==1)
    a,b=p.get('before'),p.get('after')
    expect(all(type(x)is str and HEX.fullmatch(x)for x in (a,b)))
    return a,b
def components(packets):
    neighbors=defaultdict(set)
    for p in packets:
        a,b=endpoints(p)
        neighbors[a].add(b)
        neighbors[b].add(a)
    seen=set()
    for root in neighbors:
        if root in seen:continue
        comp=set()
        queue=[root]
        while queue:
            u=queue.pop()
            if u in comp:continue
            comp.add(u);queue.extend(neighbors[u]-comp)
        yield frozenset(comp)
        seen.update(comp)
def recover(packets,anchors,byte_limit=128*1024*1024):
    """Verify each edge when reached. An edge cannot supply a value until its endpoint is known."""
    expect(type(byte_limit)is int and byte_limit>=0 and len(packets)<=65536)
    neighbors=defaultdict(list)
    for t,p in enumerate(packets):
        a,b=endpoints(p)
        neighbors[a].append((t,False))
        neighbors[b].append((t,True))
    queue=deque();known={}
    budget=byte_limit
    def offer(text):
        nonlocal budget
        expect(domain(text))
        h=digest(text)
        if h in known:
            expect(known[h]==text)
            return
        if h not in neighbors:return
        budget-=len(text.encode())
        expect(budget>=0)
        known[h]=text;queue.append(h)
    for z in anchors:offer(z)
    done=set()
    while queue:
        x=queue.popleft()
        for t,rev in neighbors[x]:
            if t in done:continue
            src=known[x]
            dst=decode(packets[t],src,reverse=rev)
            offer(dst);done.add(t)
    return {t:(known[p['before']],known[p['after']]) for t,p in enumerate(packets)if t in done}
def chain(packets,last):
    """Conservative suffix. At a gap, stop instead of substituting unrelated file bytes."""
    out={}
    for t in range(len(packets)-1,-1,-1):
        p=packets[t]
        if digest(last)!=endpoints(p)[1]:break
        prev=decode(p,last,reverse=True)
        out[t]=(prev,last)
        last=prev
    return out
