"""Independent route enumeration and a fixed-time change rule check."""
from pathlib import Path
from itertools import product
import json,random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from choices import Step,chain,at,extrema,ranges,RULES,fixed_check

def manual(schedule,steps,policy,w):
    first=None;amount=0
    for i,m in enumerate(steps):
        if first is None:
            if policy=='always':switch=True
            else:
                prior=[j for j in range(1,i)if steps[j-1].prompt>=steps[j].read+4
                       and steps[j].prompt>=steps[j-1].prompt]
                if policy=='after':switch=bool(prior)
                elif policy=='elapsed':switch=any(1<steps[j].event-steps[j-1].event<=4 for j in prior)
                else:switch=bool(i and steps[i-1].prompt>=4 and 1<schedule[i]-schedule[i-1]<=4
                             and (policy=='timer'or prior))
            if switch:first=i
        if first is None:continue
        extra=w[i-1] if i>first and 1<schedule[i]-schedule[i-1]<=4 else 0
        reads=extra+(0 if i==first else m.read)
        writing=m.write+m.read-reads
        amount+=m.read+25*m.write-reads-40*writing
    return amount

def suite():
    rng=random.Random(252900)
    cases=states=0
    for _ in range(620):
        rows=[];t=0
        for j in range(rng.randint(1,6)):
            t+=rng.randint(0,6);r=rng.randint(0,8);w=rng.randint(0,8)
            rows.append(Step(t,r+w,r,w,rng.randint(0,12)))
        costs=[b.weight(a)for a,b in zip(rows,rows[1:])]
        v=[s.event for s in rows]
        low=rng.randint(0,3)
        domain=ranges(v,low,4)
        for rule in RULES:
            signals=chain(rows,rule,4,1,4)
            vals=[manual(seq,rows,rule,costs) for seq in product(*(range(a,b+1)for a,b in domain))]
            assert extrema(rows,costs,signals,low,1,4)==(min(vals),max(vals))
            assert manual(v,rows,rule,costs)==at(rows,costs,signals,v,1,4)['difference20']
            if rule not in ('timer','confirm'):assert fixed_check(rows,costs,signals,low,1,4)==(min(vals),max(vals))
            states+=len(vals);cases+=1
    return dict(cases=cases,states=states)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
