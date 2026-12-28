"""A wrapper regression. Both branches operate only on disposable invoice fixtures."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from exercise import F,SEED,revise,prepare
from probe import run

def one(copy):
    def setup(config,work,profile):
        prepare(config,work,profile)
        path=profile/'plugin'/'quotation.ts'
        before=path.read_text()
        assert before.count('output:native.output,')==1
        if not copy:path.write_text(before.replace('output:native.output,',''))
    rq,events,stored=run([[('read',dict(path=F))],revise],custom=setup)
    assert len(events)==2 and events[1]['tool']=='revise'and len(rq)==3
    expected=dict(SEED)
    expected[F]=SEED[F].replace('units + price','units * price')
    changed=stored==expected
    status=events[1]['state']['status']
    outputs=[z['content']for z in rq[-1]['messages']if z['role']=='tool']
    assert len(outputs)==2
    assert changed and status==('completed'if copy else 'error')
    assert ('Success.'in outputs[-1])==copy
    assert outputs[-1].startswith('{"error"')!=copy
    return dict(schema=copy,status=status,expected_files=changed,success_returned=copy)
def suite():
    return [one(c)for c in (False,True,True,False,False,True)]
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
