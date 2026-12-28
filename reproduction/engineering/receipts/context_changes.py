"""Pure matching functions from the context change study."""
import unicodedata
from dataclasses import dataclass,field
# JavaScript String.trim whitespace, explicitly excluding e.g. U+0085.
WHITE='\t\n\v\f\r \xa0\u1680'+''.join(chr(c)for c in range(0x2000,0x200B))+'\u2028\u2029\u202f\u205f\u3000\ufeff'
TRANS=str.maketrans({x:y for cs,y in [('‘’‚‛',"'"),('“”„‟','"'),('‐‑‒–—―−','-'),
       ('\xa0'+''.join(chr(k)for k in range(0x2002,0x200b))+'\u202f\u205f\u3000',' ')]for x in cs})
class Unsupported(Exception):pass
class Missing(Exception):pass
def require(x):
    if not x:raise Unsupported()
def normalize(v,nfc=False):
    s=v.strip(WHITE)
    if nfc:s=unicodedata.normalize('NFC',s)
    return s.translate(TRANS)
def methods(nfc):
    return [('exact',lambda x:x),('rstrip',lambda x:x.rstrip(WHITE)),('trim',lambda x:x.strip(WHITE)),
        ('typography',lambda x:normalize(x,nfc))]
@dataclass
class Chunk:
    hint:str=''
    eof:bool=False
    ops:list=field(default_factory=list)
def locate(rows,old,start,eof,nfc):
    high=len(rows)-len(old)
    if high<start or not old:return None
    for mode,transform in methods(nfc):
        target=[transform(v) for v in old]
        found=[]
        for lo in ([high] if eof else range(start,high+1)):
            if transform(rows[lo])==target[0] and all(transform(rows[lo+k])==v for k,v in enumerate(target[1:],1)):
                found.append(lo)
                if len(found)>1:break
        if found:return found[0],mode,len(found)>1
    return None
