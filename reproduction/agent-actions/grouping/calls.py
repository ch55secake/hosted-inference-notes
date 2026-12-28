"""Lossless representation of a restricted list of ordinary tool inputs.

Only encodes or decodes data. Does not run, approve, inspect or combine commands.
For sensitive data use the pure functions in a process that already owns the data.
"""
from __future__ import annotations
import json,re,sys

class Unsupported(ValueError):
    """An unsupported action or spelling. Never a fallback to shell."""

def need(ok):
    if not ok:raise Unsupported('unsupported')

LIMIT=262144
MAX_STRING=65536
MAX_CALLS=32
INTEGER=(1<<53)-1
FIELDS={
    'read':('path','offset','limit'),
    'shell':('command','workdir','timeout','background'),
    'grep':('pattern','path','limit','include'),
    'glob':('pattern','path','limit'),
}
TAG={'read':'r','shell':'s','grep':'g','glob':'f'}
TOOL={v:k for k,v in TAG.items()}
SIZES={'timeout','limit','offset'}
ROW=re.compile(r'r(?:(?:([1-9][0-9]{0,15}):([1-9][0-9]{0,15})?)|([1-9][0-9]{0,15}))?\Z')

def binary(text):
    need(type(text)is str)
    try:return text.encode('utf-8')
    except UnicodeError:raise Unsupported('unsupported')from None

def dump(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def _reject(*args):raise Unsupported('unsupported')
def _object(pairs):
    result={}
    for k,v in pairs:
        need(k not in result)
        result[k]=v
    return result

def load(buf):
    need(type(buf)is bytes and 0<len(buf)<=LIMIT)
    try:
        return json.loads(buf.decode('utf-8'),object_pairs_hook=_object,parse_constant=_reject,parse_float=_reject)
    except (ValueError,UnicodeError,OverflowError,RecursionError):raise Unsupported('unsupported')from None

def check(name,d):
    need(type(name)is str and name in FIELDS and type(d)is dict)
    keys=FIELDS[name]
    need(keys[0]in d and d.keys()<=set(keys))
    for k,v in d.items():
        if k in SIZES:need(type(v)is int and 0<v<=INTEGER)
        elif k=='background':need(type(v)is bool)
        else:need(type(v)is str and '\0'not in v and 0<len(binary(v))<=MAX_STRING)

def validate(rows):
    need(type(rows)in (tuple,list) and 2<=len(rows)<=MAX_CALLS)
    for row in rows:
        need(type(row)in (tuple,list)and len(row)==2)
        check(*row)
    need(len(binary(dump(rows)))<=LIMIT)
    return rows

def tagged(name,d):
    seq=[TAG[name]]+[d.get(f) for f in FIELDS[name]]
    while seq[-1]is None:seq.pop()
    return seq

def short(name,d):
    if name=='read':
        size=str(d.get('limit',''))
        addr=str(d['offset'])+':' if 'offset'in d else ''
        return 'r'+addr+size+' '+d['path']
    if name=='shell'and len(d)==1:return 's '+d['command']
    return tagged(name,d)

def encode(rows,mode='short'):
    validate(rows)
    if mode=='named':
        out={'calls':[{'tool':k,'parameters':d}for k,d in rows]}
    else:
        need(mode in ('short','positional'))
        f=short if mode=='short'else tagged
        out={'q':[f(*x)for x in rows]}
    need(len(binary(dump(out)))<=LIMIT)
    return out

def untag(row):
    if type(row)is str:
        t,sep,val=row.partition(' ')
        need(sep and val)
        if t=='s':return 'shell',{'command':val}
        hit=ROW.fullmatch(t)
        need(hit is not None)
        d={'path':val}
        if hit[1]:d['offset']=int(hit[1])
        if hit[2]or hit[3]:d['limit']=int(hit[2]or hit[3])
        return 'read',d
    need(type(row)is list and row and type(row[0])is str and row[0]in TOOL)
    name=TOOL[row[0]]
    keys=FIELDS[name]
    need(2<=len(row)<=1+len(keys))
    return name,{k:v for k,v in zip(keys,row[1:])if v is not None}

def decode(payload,mode='short'):
    name='calls'if mode=='named'else 'q'
    need(type(payload)is dict and set(payload)=={name})
    items=payload[name]
    need(type(items)is list and 2<=len(items)<=MAX_CALLS)
    if mode=='named':
        need(all(type(z)is dict and set(z)=={'tool','parameters'}for z in items))
        rows=[(z['tool'],z['parameters'])for z in items]
    else:rows=[untag(z)for z in items]
    validate(rows)
    # Canonical spelling rules reject alternative tags, trailing holes and
    # numerically equal but differently typed values such as true and 1.
    need(dump(encode(rows,mode))==dump(payload))
    return rows

def representation(rows):
    return {'tool_uses':[{'recipient_name':'functions.'+k,'parameters':d}for k,d in rows]}

def estimate(rows,count,text=0,reason=False,method='group'):
    extra=text+7*bool(text)+2*bool(reason)
    n=len(rows)
    if not n:raise Unsupported()
    if method=='group'and n>1:return extra+14+count(dump(representation(rows)))
    args=sum(count(dump(d))for k,d in rows)
    grep=sum(k=='grep'for k,d in rows)
    if method=='bare':return text+args
    if method=='independent'or n==1:return extra+args+12*n+grep
    need(method=='linear')
    return extra+args+20+8*n+grep

def compact_estimate(loaded,count,text=0,reason=False):
    return text+7*bool(text)+2*bool(reason)+12+count(dump(loaded))

def main():
    try:
        need(len(sys.argv)==2 and sys.argv[1]in ('encode','expand'))
        data=load(sys.stdin.buffer.read(LIMIT+1))
        out=encode(data) if sys.argv[1]=='encode'else decode(data)
        result=binary(dump(out))
    except (Unsupported,ValueError,RecursionError,TypeError,OverflowError,KeyboardInterrupt):
        sys.stderr.write('Unsupported input. No output produced.\n')
        return 2
    sys.stdout.buffer.write(result+b'\n')
    return 0

if __name__=='__main__':sys.exit(main())
