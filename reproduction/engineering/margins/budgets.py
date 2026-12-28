"""Exceptional path only. Optimize literal cost with additional transport limits.

The ordinary optimizer is still exact when its solution fits. Otherwise restrict
each arc by line length, charge one unit per context line, and charge the exact
UTF-8 cost of the JSON string under the compact serializer. At the same join
state discard paths weakly dominated in all three costs. The scratch limits
below bound the cost of this extra search. No partial optimum is returned.
"""
import json
import core

class SearchLimit(Exception):
    pass

def wire(label,text,patch):
    return len(json.dumps(dict(source=text,path=label,patch=patch),
                          ensure_ascii=False,separators=(',',':')).encode())

def fits(label,text,patch,limits):
    return (patch.count('\n')<=limits.MAX_PATCH_ROWS and
            all(len(row.encode())<=limits.MAX_ROW_BYTES for row in patch.split('\n')) and
            wire(label,text,patch)<=limits.MAX_INPUT)

def skyline(candidates):
    """Sorted by byte price. A Fenwick tree holds the least wire cost up to each length."""
    by_length={}
    ordered=sorted({q[1]for q in candidates})
    rank={n:i+1 for i,n in enumerate(ordered)}
    result=[]
    for q in sorted(candidates):
        _,length,toll,_=q
        i=rank[length]
        while i and by_length.get(i,toll+1)>toll:
            i-=i&-i
        if i:continue
        result.append(q)
        i=rank[length]
        while i<=len(ordered):
            by_length[i]=min(by_length.get(i,toll),toll)
            i+=i&-i
    return result

def solve(rows,blocks,cap,length_budget,wire_budget,row_limit,visits=2_000_000,bucket_limit=32_768):
    if min(length_budget,wire_budget)<0:return None
    # The JSON encoder escapes quotes, tabs and backslashes, plus two bytes
    # for the LF. Use it verbatim so this also works under other row alphabets.
    bad=[0];charge=[0]
    for x in rows:
        bad.append(bad[-1]+int(1+len(x.encode())>row_limit))
        charge.append(charge[-1]+len(json.dumps(' '+x+'\n',ensure_ascii=False).encode())-2)
    frontier={(0,0):[(0,0,0,())]}
    for gap,block,layer in zip(core.gaps(rows,blocks)[:-1],blocks,core.layers(rows,blocks,cap),strict=True):
        dest={}
        for s in layer:
            i,j=block.start,block.end
            if bad[i]!=bad[i-s.b] or bad[j+s.a]!=bad[j]:continue
            cost=charge[i]-charge[i-s.b]+charge[j+s.a]-charge[j]
            for (tail,need),options in frontier.items():
                visits-=1
                if visits<0:raise SearchLimit()
                if not(s.left<=tail<=gap-s.b and need<=s.b):continue
                for price,length,toll,path in options:
                    visits-=1
                    if visits<0:raise SearchLimit()
                    if length+s.b+s.a>length_budget or toll+cost>wire_budget:continue
                    key=s.a,s.right
                    bucket=dest.setdefault(key,[])
                    bucket.append((price+s.price,length+s.b+s.a,toll+cost,path+((s.b,s.a),)))
                    if len(bucket)>=bucket_limit:raise SearchLimit()
        if not dest:return None
        frontier={k:skyline(v)for k,v in dest.items()}
    price,length,_,path=min(q for bucket in frontier.values()for q in bucket)
    return core.Result(price,length,path)

def constrained(label,text,rows,blocks,cap,limits):
    fixed=['*** Begin Patch','*** Update File: '+label]
    for block in blocks:
        fixed.append('@@')
        fixed.extend(sign+x for sign,x in block.ops)
    fixed.append('*** End Patch')
    if len(fixed)>limits.MAX_PATCH_ROWS or any(len(x.encode())>limits.MAX_ROW_BYTES for x in fixed):return None
    base='\n'.join(fixed)+'\n'
    return solve(rows,blocks,cap,limits.MAX_PATCH_ROWS-len(fixed),
                 limits.MAX_INPUT-wire(label,text,base),limits.MAX_ROW_BYTES)
