"""Read-only replay of supplied in-memory comparisons. No filesystem operations on record paths."""
import argparse,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from codec import digest,capture,decode,domain,wire
from trail import recover,endpoints
from reenter import with_positions
from projections import Denied,expect,parse,metrics
MAX_INPUT=8*1024*1024
MAX_TEXT=2*1024*1024
MAX_REPLY=8*1024*1024
MAX_BATCH=64
def unambiguous(items):
    out={}
    for k,v in items:
        expect(k not in out)
        out[k]=v
    return out
def text(z):
    expect(domain(z)and len(z.encode('utf8'))<=MAX_TEXT)
    return z
def shape(v,keys):
    expect(type(v)is dict and set(v)==set(keys.split()))
def target(r):
    expect(type(r)is dict)
    name=r.get('file')
    expect(type(name)is str and 0<len(name)<=4096 and not any(c in name for c in '\r\n\0'))
    parse(r)
    header=r['patch'].split('\n',1)[0][7:]
    expect(0<len(header)<=4096 and '\r'not in header and '\0'not in header)
    return name,header
def receipt(p):
    expect(type(p)is dict)
    expect(type(p.get('v'))is int and p['v']==1)
    expect(set(p)=={'v','before','after','record'}|({'restore'} if 'restore'in p else set()))
    endpoints(p)
    return target(p['record'])
def list_of(v,least=1):
    expect(type(v)is list and least<=len(v)<=MAX_BATCH)
    return v
def process(action,v,include=False,propose=False):
    expect(not propose or action=='recover')
    if action=='capture':
        shape(v,'record before after')
        r=v['record'];a=text(v['before']);b=text(v['after'])
        target(r)
        packet=capture(r,a,b)
        expect(decode(packet,a)==b and decode(packet,b,True)==a)
        if include:return packet
        return dict(bidirectional=True,extra_json_bytes=wire(packet)-wire(r),has_hint='restore'in packet)
    if action in ('forward','reverse'):
        shape(v,'packet source')
        receipt(v['packet'])
        result=text(decode(v['packet'],text(v['source']),action=='reverse'))
        out=dict(matches=True,reconstructed_bytes=len(result.encode()))
        if include:out['text']=result
        return out
    if action=='recover':
        shape(v,'packets anchors')
        entries=list_of(v['packets'])
        scope={receipt(p)for p in entries}
        expect(len(scope)==1)
        roots=[text(t)for t in list_of(v['anchors'],0)]
        if propose:
            expect(len(roots)==1)
            done=with_positions(entries,roots[0],limit=16*1024*1024)
        else:done=recover(entries,roots,byte_limit=16*1024*1024)
        out={'updates':len(entries),'reconstructed':sorted(done),
             'withheld':[j for j in range(len(entries))if j not in done]}
        if include:
            expect(sum(len(x.encode()) for t in done.values()for x in t)<=MAX_REPLY)
            out['pairs']=[dict(position=i,before=text(a),after=text(b))for i,(a,b) in done.items()]
        return out
    if action=='net':
        shape(v,'entries starts final')
        recs=list_of(v['entries']);starts=list_of(v['starts']);last=text(v['final'])
        expect(len(recs)==len(starts) and len({target(q)for q in recs})==1)
        for r,a in zip(recs,starts):
            packet=capture(r,text(a),last)
            expect(decode(packet,a)==last)
        vals=metrics(recs)
        return dict(entries=len(recs),net_rows=vals['first'],summed_rows=vals['all'],last_rows=vals['last'],
                    excess_rows=vals['surplus'],all_compare_to_final=True)
    raise Denied()
def main():
    parser=argparse.ArgumentParser(description='In-memory consistency check for one ordered LF-text target. JSON stdin only.')
    parser.add_argument('mode',choices=['capture','forward','reverse','recover','net'])
    parser.add_argument('--include-content',action='store_true',help='Allow supplied or reconstructed source and its fingerprints on stdout.')
    parser.add_argument('--use-positions',action='store_true',help='For recover with one terminal anchor, test the positional walk and return only verified pairs.')
    args=parser.parse_args()
    try:
        raw=sys.stdin.buffer.read(MAX_INPUT+1)
        expect(len(raw)<=MAX_INPUT)
        v=json.loads(raw.decode('utf8'),object_pairs_hook=unambiguous,parse_constant=lambda _:expect(False))
        reply=process(args.mode,v,args.include_content,args.use_positions)
        b=json.dumps(reply,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')
        expect(len(b)<=MAX_REPLY)
    except (Denied,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError,UnicodeError):
        print('{"accepted":false,"reason":"invalid input, inconsistent evidence or size limit"}')
        return 2
    sys.stdout.buffer.write(b+b'\n')
    return 0
if __name__=='__main__':sys.exit(main())
