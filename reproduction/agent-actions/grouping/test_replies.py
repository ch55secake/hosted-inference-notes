"""Public decoder stress cases. No agent sessions or credentials."""
from pathlib import Path
import random,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replies import encode_texts,decode_texts,Unsupported,LIMIT
def suite():
    rng=random.Random(82521)
    words=['🚲','3\nYES','\n','\r','\0','字','[',']','error','\',','{','\t','é','x']
    for _ in range(1000):
        parts=[''.join(rng.choices(words,k=rng.randrange(28)))for i in range(rng.randrange(2,33))]
        s=encode_texts(parts)
        assert decode_texts(s,len(parts))==parts
    refused=0
    for s,n in [('0\n',2),('0\n00\n',2),('0\n0\nextra',2),('0\n0\n',True),('1\né0\n',2),('1\na2\n',2),
               ('-1\n0\n',2),('1\na0\n',33),('0\n\ud800',2),('0\n'+'z'*LIMIT,2)]:
        try:decode_texts(s,n)
        except Unsupported:refused+=1
        else:raise AssertionError()
    return {'random':1000,'malformed':refused}
if __name__=='__main__':
    if not __debug__:raise SystemExit(2)
    print(json.dumps(suite(),sort_keys=True))
