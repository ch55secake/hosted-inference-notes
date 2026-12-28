"""Deterministic demonstration with ordinary text and fabricated data. Python 3.14+."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from transport import Replay,compact,restore
from service import page,Buffers
from stream9 import LevelNine

def demo():
    base=(HERE/'sample.txt').read_bytes()
    examples=[base,base.replace(b'four',b'five'),base+b'\nA new, final paragraph.\n']
    assert len(set(examples))==3
    normal={k:Replay()for k in ['file','rendered','page']}
    other={k:LevelNine()for k in normal}
    cache=Buffers()
    hits=0
    for i in range(30):
        key=i%4;revision=(i//7)%3
        data=examples[revision]
        prev=cache.peek(key,revision)
        if prev is not None:
            hits+=1;assert prev==data
        cache.finish([(key,revision,data)])
        offset=(i*3)%10+1
        a=page(data,offset,3)
        packet=compact(a)
        assert restore(packet)==a
        rendered=a.display('sample.txt',offset).encode()
        for name,x in [('file',data),('rendered',rendered),('page',packet)]:
            normal[name].add(key,x);other[name].add(key,x)
    out=dict(hits=hits)
    for name,x in normal.items():
        row=x.finish();control=other[name].finish()
        assert row['stream9']==control['stream9'] and row['items']==30
        row['repeat_stream9']=control['repeat_stream9']
        out[name]=row
    return out
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(demo(),sort_keys=True,indent=2))
