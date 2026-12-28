"""Pre-request risk flags for an adjacent step, a compaction or a return.
Receive numeric metadata from a caller with permission to view this session.
The caller must clear state on a session or route change. No requests are made.
"""
from dataclasses import dataclass
from collections import Counter
LEVELS=(4096,8192,16384)
MINUTES=(0,30,60,240,480)
def positive(x):return type(x)is int and 0<x<=2**53-1

@dataclass(frozen=True,slots=True)
class Lead:
    # Before the current request. The timestamp is from the most recent
    # user or synthetic event since the preceding assistant message.
    prior_prompt:int=0
    streamed:int|None=None
    trigger:int|None=None
    compact:bool=False
    adjacent:int|None=None
    multipart:int|None=None
    def flag(self,level=8192,minutes=480,extend=False):
        if not positive(level) or type(minutes)is not int or minutes<0:
            raise ValueError('threshold')
        if self.compact is True:return 'compaction'
        if positive(self.adjacent)and self.adjacent>=level:return 'ordinary'
        if extend and positive(self.multipart)and self.multipart>=level:return 'multipart'
        if (positive(self.prior_prompt) and self.prior_prompt>=level and
            positive(self.streamed)and positive(self.trigger)and
            self.trigger-self.streamed>minutes*60000):
            return 'return'
        return None

def tally(y,flag,limit=8192,zero=False):
    if type(y)is not int or y<0 or not positive(limit):raise ValueError('counter')
    high=y>=limit
    c=Counter(n=1,fresh=y,large=high,volume=high*y,flagged=int(bool(flag)),
              captured=y*bool(high and flag),missed=y*bool(high and not flag),
              zero_flagged=int(bool(flag and zero)))
    c[('tp' if high else 'fp') if flag else ('fn' if high else 'tn')]+=1
    return c
