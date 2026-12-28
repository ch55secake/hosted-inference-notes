"""Pure message transformation from the research relay. No server or I/O."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import compact
digest=lambda b:hashlib.sha256(b).hexdigest()
serialize=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode()

def transform(line,arm):
    if arm not in ('full','compact'):raise ValueError('condition')
    try:p=json.loads(line)
    except ValueError:return line,None
    if not isinstance(p,dict) or p.get('jsonrpc')!='2.0' or 'id' not in p or 'method' in p or 'error' in p:return line,None
    r=p.get('result')
    if not isinstance(r,dict):return line,None
    if 'tools' in r and isinstance(r['tools'],list):
        return line,dict(kind='tools',n=len(r['tools']),sha=digest(serialize(r['tools'])),schema=digest(serialize([{k:v for k,v in t.items() if k!='description'} for t in r['tools']])))
    if not {'serverInfo','protocolVersion','capabilities'}<=r.keys():return line,None
    before=r.get('instructions')
    if not isinstance(before,str):return line,None
    other={k:v for k,v in r.items() if k!='instructions'}
    candidate=compact.compact_instructions(r,server_key='codegraph',enabled=arm=='compact')
    after=candidate if candidate is not None else before
    entry=dict(kind='guide',changed=before!=after,before=digest(before.encode()),after=digest(after.encode()),
               before_bytes=len(before.encode()),after_bytes=len(after.encode()),other=digest(serialize(other)))
    if before==after:return line,entry
    # Keep every non-guide byte unchanged. Unknown framing, duplicates or escapes cause abstention.
    match=json.dumps(before,ensure_ascii=False).encode()
    if line.count(match)!=1:return line,{**entry,'changed':False,'after':entry['before'],'after_bytes':entry['before_bytes'],'declined':True}
    edited=line.replace(match,json.dumps(after,ensure_ascii=False).encode(),1)
    q=json.loads(edited)
    if q!={**p,'result':{**r,'instructions':after}}:raise ValueError('unexpected edit')
    return edited,entry
