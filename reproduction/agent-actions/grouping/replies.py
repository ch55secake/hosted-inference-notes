"""Strict byte-length framing of already authorized text results. No command dispatch."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from calls import binary,need,Unsupported
LIMIT=2<<20

def encode_texts(replies):
    need(type(replies) in (list,tuple) and 2<=len(replies)<=32)
    buf=bytearray()
    for v in replies:
        raw=binary(v)
        need(len(buf)+len(raw)<=LIMIT)
        buf.extend(str(len(raw)).encode()+b'\n'+raw)
        need(len(buf)<=LIMIT)
    return bytes(buf).decode('utf8')

def decode_texts(data,number):
    need(type(number) is int and 2<=number<=32)
    b=binary(data);need(len(b)<=LIMIT)
    index=0;out=[]
    for _ in range(number):
        j=b.find(b'\n',index,min(index+9,len(b)))
        need(j>index and b[index:j].isdigit())
        width=int(b[index:j]);end=j+1+width
        need(end<=len(b) and str(width).encode()==b[index:j])
        try:v=b[j+1:end].decode()
        except UnicodeError:raise Unsupported()from None
        out.append(v)
        index=end
    need(index==len(b))
    return out
