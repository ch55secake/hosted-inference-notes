"""Preserve the original response for unknown inputs. Contains no upstream instructions."""
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from message import transform
import compact
fixtures=json.loads((Path(__file__).resolve().parents[1]/'data/guide-sizes.json').read_bytes())
assert fixtures['original']['sha256']==compact._GUIDE_SHA256
assert fixtures['original']['utf8_bytes']==compact._GUIDE_BYTES
assert hashlib.sha256(compact._PREFIX.encode()).hexdigest()==fixtures['replacement_prefix']['sha256']
guide=compact._MARKER.ljust(compact._GUIDE_BYTES,'*')
result={'serverInfo':{'name':'codegraph','version':'1.6.7'},'instructions':guide,
        'capabilities':{},'protocolVersion':'sample'}
obj={'jsonrpc':'2.0','id':1,'result':result}
for g in (guide,guide+' ',guide[:-1],guide[::-1],'',True,[],None,{'text':guide}):
    z={**result,'instructions':g}
    for enabled in [None,False,True,1,'true']:
        assert compact.compact_instructions(z,server_key='codegraph',enabled=enabled) is None
    raw=json.dumps({**obj,'result':z}).encode()
    for mode in ('full','compact'):
        assert transform(raw,mode)[0]==raw
for wire in (b'not json',b'{}',b'[]',b'{"id":1,"jsonrpc":"2.0","result":{"tools":[]}}',b'{"method":"sample"}'):
    assert transform(wire,'compact')[0]==wire
print('Guide digest and no-change controls verified')
