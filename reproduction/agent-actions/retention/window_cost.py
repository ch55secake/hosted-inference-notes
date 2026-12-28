"""A conditional cache-duration calculation on local numeric records.
stdin contains one episode per line, each a JSON array of [milliseconds,
prompt, cache read, five-minute cache write, completion] rows.
No provider traffic or data-dependent commands. Output consists of pooled
numeric quantities under the stated hypothetical conversion of writes.
"""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from window import units,saving,whole,valid,SHORT,LONG,bounds

@dataclass(frozen=True,slots=True)
class Step:
    event:int
    prompt:int
    read:int
    write:int
    output:int
    def __post_init__(self):
        valid(whole(self.event))
        valid(all(whole(z) and 0<=z<=2**53-1 for z in
                  (self.read,self.prompt,self.write,self.output)))
        valid(self.read+self.write<=self.prompt)
    @property
    def ordinary(self):return self.prompt-self.read-self.write
    @property
    def baseline(self):return units(self.ordinary,self.read,self.write,self.output)
    def weight(self,before,offset=0):
        valid(whole(offset)and offset>=0)
        return min(self.write,max(0,before.prompt-self.read-offset))

def screen(rows,lag=None):
    valid(0<len(rows)<=4096)
    c=Counter(episodes=1,steps=len(rows))
    for q in rows:
        c.update(ordinary=q.ordinary,read=q.read,write=q.write,output=q.output,base20=q.baseline)
    weights=[b.weight(a)for a,b in zip(rows,rows[1:])]
    c['untimed']=sum(weights)
    c.update(bounds([r.event for r in rows],weights,lag))
    for k in ('untimed','lo','hi','point'):
        c[k+'_difference20']=saving(c['write'],c[k])
    return c

def cli(pipe):
    stats=Counter()
    for line in pipe:
        valid(len(line)<2**22)
        items=json.loads(line)
        valid(type(items)is list and all(type(i)is list and len(i)==5 for i in items))
        stats.update(screen([Step(*q)for q in items]))
    valid(stats['episodes']>0)
    return stats
if __name__=='__main__':
    try:
        valid(len(sys.argv)==1)
        ans=cli(sys.stdin.buffer)
        print(json.dumps(ans,sort_keys=True))
    except Exception:
        sys.stderr.write('Need ordered numeric episodes with supported counters.\n')
        raise SystemExit(2)
