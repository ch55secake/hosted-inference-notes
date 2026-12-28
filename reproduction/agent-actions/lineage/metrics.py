"""Read-only metrics for old and new sequences of exact LF strings."""
from collections import Counter
from correspond import align,Refusal

def visible_pairs(before,after,ops):
    # Yields unchanged context as well as the gaps that a unified display omits.
    old=new=0
    rows={}
    for h in ops:
        assert h.i-old==h.j-new>=0
        for i in range(old,h.i):rows[i]=new+i-old
        old=h.i;new=h.j
        for r,_ in h.ops:
            sign=r[0]
            if sign==' ':rows[old]=new
            if sign!='+':old+=1
            if sign!='-':new+=1
    assert len(before)-old==len(after)-new>=0
    for i in range(old,len(before)):rows[i]=new+i-old
    assert all(before[i]==after[j] for i,j in rows.items())
    return rows

def tracked_pairs(before,edits):
    i=j=0;out={};target=[]
    for p,m,repl in edits:
        assert i<=p<=p+m<=len(before)
        for old in range(i,p):out[old]=old+j-i
        target.extend(before[i:p]);target.extend(repl)
        j+=p-i+len(repl);i=p+m
    for old in range(i,len(before)):out[old]=old+j-i
    target.extend(before[i:])
    return tuple(target),out

def match_one(result,x,y):
    # The lowest path in the optimal grid corridor. Check the witness directly.
    pairs={};a=b=-1
    for _,i,j,_ in result.envelope():
        assert i>a and j>b and x[i]==y[j]
        a=i;b=j;pairs[i]=j
    assert len(pairs)==result.matches
    return pairs

def candidates(x,y,r):
    freq=Counter(x)
    where={};seen=set()
    for j,v in enumerate(y):
        if v in seen:where.pop(v,None)
        else:seen.add(v);where[v]=j
    unique={i:where[v]for i,v in enumerate(x)if v in where}
    same={i:i for i,v in enumerate(x)if i<len(y)and y[i]==v}
    return {'whole':same if x==y else {},'same':same,'unique':unique,
            'both_unique':{i:j for i,j in unique.items()if freq[x[i]]==1},
            'chosen':match_one(r,x,y),'forced':r.pairs()}

def score(mapping,truth,subset=None):
    if subset is not None:mapping={i:j for i,j in mapping.items()if i in subset}
    found=len(mapping)
    correct=sum(truth.get(i)==j for i,j in mapping.items())
    missing=sum(i not in truth for i in mapping)
    assert correct+missing<=found
    return {'emitted':found,'agree':correct,'removed':missing,'misplaced':found-correct-missing,
            'different':found-correct,'any_different':int(found!=correct),'moved':sum(i!=j for i,j in mapping.items())}

def compare(x,y,truth):
    assert all(x[i]==y[j]for i,j in truth.items())
    assert list(truth)==sorted(truth) and all(a<b for a,b in zip(truth.values(),list(truth.values())[1:]))
    totals=Counter(files=1,old=len(x),new=len(y),same_file=int(x==y),
       observed_matches=len(truth),observed_moved=sum(i!=j for i,j in truth.items()))
    totals['missing_old']=len(x)-len(truth)
    totals['new_rows']=len(y)-len(truth)
    try:r=align(x,y)
    except Refusal as ex:
        totals['decline_'+str(ex)]=1
        return totals,None
    out=Counter(files=1,old=len(x),new=len(y),observed_matches=len(truth),matches=r.matches,
                observed_moved=totals['observed_moved'],extra=r.matches-len(truth),cells=r.cells,probes=r.probes,
                all_forced=int(r.forced==r.matches),ambiguous=r.matches-r.forced,
                affected=int(r.matches!=r.forced),moved_file=int(bool(totals['observed_moved'])))
    assert out['extra']>=0
    choices=candidates(x,y,r)
    for name,mapping in choices.items():
        vals=score(mapping,truth)
        assert all(x[k]==y[v] for k,v in mapping.items())
        out.update({name+'_'+label:v for label,v in vals.items()})
    out['forced_nonempty']=sum(bool(x[k].strip())for k in choices['forced'])
    out['ambiguous_nonempty']=sum(bool(x[k].strip())for k in choices['chosen'] if k not in choices['forced'])
    out['forced_moved_agree']=sum(i!=j and truth.get(i)==j for i,j in choices['forced'].items())
    out['forced_outside_both_unique']=sum(i not in choices['both_unique']for i in choices['forced'])
    if not out['extra']:assert out['forced_different']==0
    return totals,out

def summary(tab,tag,x,y,truth):
    base,rows=compare(x,y,truth)
    tab[tag+'_scope'].update(base)
    if rows is not None:
        tab[tag+'_tested'].update(rows)
        tab[tag+('_nonminimal' if rows['extra'] else '_minimal')].update(rows)
    return rows
