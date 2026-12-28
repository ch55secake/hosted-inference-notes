"""Lossless aid for a *displayed* OpenCode file diff. LF text and a single modified target.

The producer must hold both actual versions. The receiver may start at either
endpoint. It checks the bound SHA-256 values, hunk coordinates and redisplay.
No supplied filename is resolved or opened. No editing or command interface.
"""
from hashlib import sha256
from collections import Counter
import json
from projections import parse,rows,matches,expect,Denied,WHITE

def digest(text):return sha256(text.encode('utf8')).hexdigest()
def wire(x):return len(json.dumps(x,ensure_ascii=False,separators=(',',':')).encode('utf8'))
def domain(text):
    return type(text)is str and '\r'not in text and '\0'not in text and not text.startswith('\ufeff')
def units(text):
    seq=rows(text);lack=bool(seq) and not text.endswith('\n')
    return [(v,lack and i+1==len(seq))for i,v in enumerate(seq)]
def pack(seq):
    if not seq:return ''
    expect(all(not missing for _,missing in seq[:-1]))
    expect(not seq[-1][1]or seq[-1][0]!='')
    return ''.join(x if missing else x+'\n'for x,missing in seq)
def lines(pieces,before,after):
    x=rows(before);y=rows(after)
    for h in pieces:
        i=h.i;j=h.j
        for shown,missing in h.ops:
            sign=shown[0];z=x[i] if sign!='+'else y[j]
            if sign==' ':expect(z==y[j])
            yield sign,z,shown[1:]
            i+=sign!='+';j+=sign!='-'
def skipped(sign,row):return (sign+row).startswith(('+++','---'))
def width(all_lines):
    return min((len(v)-len(v.lstrip(WHITE))for s,v,_ in all_lines
               if not skipped(s,v) and v.strip(WHITE)),default=0)

def encode(pieces,before,after):
    expect(domain(before)and domain(after)and matches(pieces,before,after))
    ts=list(lines(pieces,before,after))
    cut=width(ts);seen=Counter()
    exceptions={k:[] for k in ('+','-','both')}
    stats=Counter(records=1,indented=int(cut>0),changed=int(before!=after))
    for sign,row,visible in ts:
        role={' ':'context','-':'minus','+':'plus'}[sign]
        stats[role+'_rows']+=1
        stats['display_rows']+=1
        stats['display_utf8']+=len(visible.encode())+2
        stats['raw_utf8']+=len(row.encode())+2
        n=0 if skipped(sign,row)else cut
        prefix=row[:n]
        expect(visible==row[n:]and not prefix.strip(WHITE))
        if prefix:
            stats['erased']+=1;stats[role+'_erased']+=1
            stats['lost_utf8']+=len(prefix.encode())
            stats['lost_wire']+=wire(prefix)-2
            stats[role+'_nonblank']+=int(bool(row.strip(WHITE)))
        if sign==' ':continue
        for key in (sign,'both'):
            if prefix!=' '*cut:exceptions[key].append([seen[key],prefix])
            seen[key]+=1
    expect(stats['lost_utf8']==stats['raw_utf8']-stats['display_utf8'])
    stats['affected']=int(stats['erased']>0)
    stats['addition_loss']=int(stats['plus_erased']>0)
    stats['removal_loss']=int(stats['minus_erased']>0)
    stats['signed_nonblank_loss']=int(stats['plus_nonblank']+stats['minus_nonblank']>0)
    result={}
    for field,key in [('forward','+'),('reverse','-'),('both','both')]:
        hint=None
        if stats['erased']:
            hint=[cut,exceptions[key]]if exceptions[key]else cut
        result[field]=hint
        stats[field+'_wire']=0 if hint is None else len(',"restore":')+wire(hint)
        stats[field+'_exceptions']=len(exceptions[key])
    return result,stats

def unpack_hint(hint):
    if hint is None:return 0,{}
    if type(hint)is int:
        expect(0<hint<=2_097_152);return hint,{}
    expect(type(hint)is list and len(hint)==2)
    width,values=hint
    expect(type(width)is int and 0<width<=2_097_152 and type(values)is list)
    last=-1;table={}
    for pair in values:
        expect(type(pair)is list and len(pair)==2)
        k,pre=pair
        expect(type(k)is int and k>last and type(pre)is str and len(pre)<=width and not pre.strip(WHITE))
        expect('\n'not in pre and '\r'not in pre)
        last=k;table[k]=pre
    return width,table
def walk(pieces,src,*,reverse=False,mode='literal',hint=None,limit=16*1024*1024):
    """Consume the absolute hunk ranges. Literal and positions are diagnostic baselines."""
    expect(domain(src)and mode in ('positions','literal','both','one'))
    size,exceptions=unpack_hint(hint)
    take,emit=('+','-')if reverse else ('-','+')
    xs=units(src);ys=[];index=cursor=spent=0
    for h in pieces:
        start,out=(h.j,h.i)if reverse else (h.i,h.j)
        expect(cursor<=start<=len(xs))
        ys.extend(xs[cursor:start])
        expect(len(ys)==out)
        cursor=start
        for text,m in h.ops:
            s,r=text[0],text[1:]
            count=(s==emit or mode=='both'and s==take)
            if count:
                extra=exceptions.get(index)
                n=size if extra is None else len(extra)
                spent+=n+len(r)
                expect(spent<=limit)
                r=(' '*size if extra is None else extra)+r
                index+=1
            if s!=emit:
                expect(cursor<len(xs))
                item=xs[cursor];cursor+=1
                if mode=='literal'or (s==take and mode=='both'):expect((r,m)==item)
                if s==' ':ys.append(item)
            else:
                ys.append((r,m))
    expect(not exceptions or max(exceptions)<index)
    ys.extend(xs[cursor:])
    return pack(ys)
def capture(entry,before,after):
    p=parse(entry)
    hints,counts=encode(p,before,after)
    # Reject captures that exceed either direction's default reconstruction limits.
    unpack_hint(hints['both'])
    if counts['raw_utf8']>16*1024*1024:
        expect(sum(len(v) for s,v,_ in lines(p,before,after) if s!=' ')<=16*1024*1024)
    d=dict(v=1,before=digest(before),after=digest(after),record=entry)
    if hints['both']is not None:d['restore']=hints['both']
    return d
def decode(packet,source,reverse=False):
    expect(type(packet)is dict and type(packet.get('v'))is int and packet['v']==1)
    expect(set(packet)in ({'v','before','after','record'},{'v','before','after','record','restore'}))
    a,b=('after','before')if reverse else ('before','after')
    expect(domain(source)and digest(source)==packet[a])
    p=parse(packet['record'])
    dest=walk(p,source,reverse=reverse,mode='both',hint=packet.get('restore'))
    expect(domain(dest) and digest(dest)==packet[b])
    x,y=(dest,source) if reverse else (source,dest)
    # Redisplay against the reconstructed pair as an independent consistency check.
    expect(matches(p,x,y))
    return dest
