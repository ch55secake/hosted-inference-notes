"""Pure row reversal used by the byte order mark tests. Extracted from the symbolic control."""
from projections import rows
from context_changes import locate

def swapped(text,ops,nfc=False):
    # withCompletedDiffs rejects fallback for any empty old or new body.
    # Input is the target's parsed original patch. No role extension here.
    base=rows(text.lstrip('\ufeff'));moves=[];pos=0
    for chunk in ops:
        if chunk.hint:
            match=locate(base,[chunk.hint],pos,False,nfc)
            if not match:return None
            pos=match[0]+1
        left=[v for sign,v in chunk.ops if sign!='-']
        right=[v for sign,v in chunk.ops if sign!='+']
        if not left or not right:return None
        hit=locate(base,left,pos,chunk.eof,nfc)
        if not hit and left[-1]=='':
            left.pop()
            if right and right[-1]=='':right.pop()
            hit=locate(base,left,pos,chunk.eof,nfc)
        if not hit:return None
        pos=hit[0]+len(left)
        moves.append((hit[0],pos,right))
    for i,j,repl in reversed(moves):base[i:j]=repl
    return ('\n'.join([*base,''])).lstrip('\ufeff')
