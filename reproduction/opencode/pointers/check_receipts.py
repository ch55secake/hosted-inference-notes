"""Analyze fixed synthetic Go and Rust delivery checks without running a client."""
from pathlib import Path
import json,sys
def check(x):
    if not x:raise ValueError('inconsistent controlled observations')
def verify(ledger):
    rows=[json.loads(v) for v in ledger.read_bytes().splitlines()]
    check(len(rows)==14)
    n=0
    for path in ('invoice.go','src/lib.rs'):
        group={r['condition']:r for r in rows if r['file']==path}
        check(set(group)==set('plain manual plugin stale different named local'.split()))
        for arm,x in group.items():
            named=arm in ('local','named')
            carries=arm in ('manual','plugin','local','named')
            check(x['verified'] and x['local']==(arm=='local') and x['ticket']==(arm!='local'))
            check(x['bytes']==90 and set(x['http'])==({'answer'} if named else {'answer','title'}))
            check([r['title'] for r in x['flags']]==([False] if named else [False,True]))
            for f in x['flags']:
                check(not f['source'] and f['location']==carries and f['exact']==carries)
            for v in x['http'].values():check(v['size']>0 and len(v['raw'])==len(v['user'])==64)
            if carries:check(x['http']['answer']==group['manual']['http']['answer'])
            n+=len(x['http'])
        check(group['stale']['http']==group['plain']['http'])
        check(group['manual']['http']==group['plugin']['http'])
        check(group['plain']['http']!=group['manual']['http'])
        check(group['different']['http']['answer']!=group['plugin']['http']['answer'])
    check(n==24)
    print('Two languages, 14 independent fresh profiles and 24 received requests verified')
if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('receipts.jsonl'))
