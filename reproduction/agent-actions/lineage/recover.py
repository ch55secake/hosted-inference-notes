"""Study conditional placements under an explicit span-survival promise."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pending import replay,tracked_pairs
from bounds import targets

def count():
    out=defaultdict(Counter)
    for (stage,lang,group,task),x,pieces,z in replay():
        if len(pieces)<2:continue
        for b,(a,k,v)in enumerate(pieces):
            prior=pieces[:b]+pieces[b+1:]
            y,known=tracked_pairs(x,prior)
            expected=a+sum(len(t)-s for l,s,t in pieces[:b])
            deletes=sum(m for p,m,t in prior);inserts=sum(len(t)for p,m,t in prior)
            assert len(x)-deletes==len(y)-inserts==len(known)
            row=Counter(n=1,shifted=expected!=a)
            for w in (0,1):
                assert all(known[i]==expected+i-a for i in range(max(0,a-w),min(len(x),a+k+w)))
                h='neighbors_' if w else 'bare_'
                s=targets(x,y,a,k,margin=w)
                opt=sorted(d for j,d,i in s.costs)
                row[h+'tied_best']=opt.count(opt[0])>1
                best=[j for j,d,i in s.costs if d==opt[0]]
                row[h+'unique_best']=len(best)==1
                row[h+'wrong_best']=len(best)==1 and best!=[expected]
                direct=s.possible(deletes,inserts)
                assert direct==s.possible(deletes,inserts,exact=True)and expected in direct
                row[h+'unique']=len(s.costs)==1
                row[h+'unique_bound']=len(direct)==1
                row[h+'ambiguous']=len(direct)>1
                row[h+'all_hypotheses']=len(s.costs)
                row[h+'bound_hypotheses']=len(direct)
                for slack in (0,1,4,16,64):
                    d=deletes+slack;i=inserts+slack
                    band=tuple(j for j,_,_ in s.costs if a-d<=j<=a+i)
                    cand=s.possible(d,i)
                    assert expected in cand and set(cand)<=set(band)
                    row[h+'band_'+str(slack)]=len(band)==1
                    row[h+'opt_'+str(slack)]=len(cand)==1
            for g in ('all',stage,lang,'insertions'if not k else 'body','shifted'if expected!=a else 'unchanged'):
                out[g].update(row)
    assert out['all']['n']==602
    return out
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(count(),sort_keys=True,indent=2))
