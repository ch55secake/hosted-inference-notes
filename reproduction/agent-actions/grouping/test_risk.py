"""Exercise preflight precedence, incomplete observations and alert counts."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from risk import Lead,tally,LEVELS,MINUTES
def suite():
    tested=0
    for limit in LEVELS:
        assert Lead(adjacent=limit).flag(limit)=='ordinary'
        assert not Lead(multipart=limit).flag(limit)
        assert Lead(multipart=limit).flag(limit,extend=True)=='multipart'
        assert Lead(compact=True).flag(limit)=='compaction'
        assert Lead(compact=True,adjacent=limit).flag(limit)=='compaction'
        for minutes in MINUTES:
            begin=90000000
            for offset in [-1,0,1]:
                for size in [limit-1,limit,limit+1]:
                    r=Lead(size,begin,begin+minutes*60000+offset)
                    flag=r.flag(limit,minutes)
                    assert (flag=='return')==(size>=limit and offset>0)
                    q=tally(size,flag,limit)
                    assert q['captured']+q['missed']==q['volume']
                    assert q['tp']+q['fp']==q['flagged']
                    assert q['tp']+q['fn']==q['large']
                    assert q['tp']+q['fp']+q['fn']+q['tn']==1
                    tested+=1
        for a in [0,False,None,-105,0.1,2**60,'long']:
            assert Lead(limit,a,999999999).flag(limit)is None
            assert Lead(limit,1,a).flag(limit)is None
            assert Lead(adjacent=a).flag(limit)is None
        assert tally(0,'compaction',limit)['fp']==1
    return dict(boundaries=tested)
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
