"""Whole-file verification of versions proposed by one positional backwards pass."""
from projections import parse,Denied,expect
from codec import digest,domain,walk,unpack_hint
from trail import endpoints,recover
def minus_hint(pieces,hint):
    """Convert the bidirectional signed ordinals to minus-only ordinals."""
    width,tab=unpack_hint(hint)
    exc=[];all_rows=negative=0
    for h in pieces:
        for row,_ in h.ops:
            if row[0]==' ':continue
            if row[0]=='-':
                if all_rows in tab:exc.append([negative,tab[all_rows]])
                negative+=1
            all_rows+=1
    expect(not tab or max(tab)<all_rows)
    return [width,exc]if exc else width or None
def positions(packets,last,*,size_limit=4*1024*1024):
    """Proposals only. Never expose their contents as trusted or write them to a checkout."""
    expect(domain(last)and len(last)<=size_limit)
    current=last
    for p in reversed(packets):
        h=parse(p['record'])
        hint=minus_hint(h,p.get('restore'))
        try:
            value=walk(h,current,reverse=True,mode='positions',hint=hint,limit=size_limit)
            expect(domain(value) and len(value)<=size_limit)
        except Denied:continue
        current=value
        yield value
def with_positions(packets,last,*,limit=128*1024*1024):
    pool={k for p in packets for k in endpoints(p)}
    def authorized():
        yield last
        for value in positions(packets,last):
            if digest(value)in pool:yield value
    return recover(packets,authorized(),byte_limit=limit)
