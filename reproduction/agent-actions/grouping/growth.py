"""Counter arithmetic on consecutive completed assistant decisions.

Counts only. No prompt reconstruction, credential access or network.
All terms use client-reported counters except per-tool response lengths.
"""
from dataclasses import dataclass
from collections import Counter

KNOWN={'read','shell','glob','grep','patch'}

@dataclass(frozen=True,slots=True)
class Counts:
    fresh:int
    cached:int
    visible:int
    reasoning:int
    written:int=0
    @property
    def prompt(self):return self.fresh+self.cached
    def usable(self):
        return (all(type(x) is int and x>=0 for x in
            (self.fresh,self.cached,self.visible,self.reasoning,self.written))
            and self.prompt>0 and self.written==0 and self.visible>0)
    def regime(self):
        if self.cached==0:return 'zero'
        return 'multiple' if self.cached%128==0 else 'other'

@dataclass(frozen=True,slots=True)
class Forecast:
    previous:Counts
    calls:int
    searches:int
    result:int
    def __post_init__(self):
        if (not self.previous.usable() or not all(type(x) is int for x in
            (self.calls,self.searches,self.result)) or self.calls<1 or
            self.result<0 or not 0<=self.searches<=self.calls):
            raise ValueError("invalid counts")
    @property
    def frame(self):return 2+8*self.calls+self.searches
    @property
    def increment(self):
        return self.previous.visible+self.previous.reasoning+self.result+self.frame
    @property
    def fresh(self):return self.increment+3

def discrepancy(out,k,x):
    size=abs(x)
    out[k+'_exact']+=int(size==0)
    out[k+'_error']+=x
    out[k+'_absolute']+=size
    out[k+'_gt2']+=int(size>2)
    out[k+'_gt128']+=int(size>128)
    out[k+'_gt1024']+=int(size>1024)
    out[k+'_gt8192']+=int(size>8192)
    out[k+'_under']+=int(x<0)

def compare(f,later):
    if not later.usable():raise ValueError("invalid next counts")
    earlier=f.previous
    delta=later.prompt-earlier.prompt
    cache_error=earlier.prompt-3-later.cached
    delta_error=f.increment-delta
    fresh_error=f.fresh-later.fresh
    if delta_error-cache_error!=fresh_error:raise ArithmeticError()
    v,r=earlier.visible,earlier.reasoning
    c=Counter(pairs=1,tools=f.calls,searches=f.searches,framing=f.frame,
              previous_output=v,previous_reasoning=r,result=f.result,
              increment=delta,prior=earlier.prompt,current=later.prompt,
              non_growing=delta<=0,prior_fresh=earlier.fresh,
              fresh=later.fresh,cached=later.cached,next_zero=later.cached==0,
              next_multiple=later.cached>0 and later.cached%128==0,positive_reason=r>0,
              exact_both=(delta_error==cache_error==0),shift=3,
              forecast_increment=f.increment,forecast_fresh=f.fresh,
              beyond_prior=later.cached>earlier.prompt,
              cache_shortfall=max(cache_error,0),excess_cache=max(-cache_error,0))
    for name,pred in [('results',f.result),('visible',v+f.result),('no_reason',f.increment-r),
                      ('no_grep',f.increment-f.searches),('full',f.increment)]:
        discrepancy(c,'growth_'+name,pred-delta)
        discrepancy(c,'fresh_'+name,pred+3-later.fresh)
    discrepancy(c,'fresh_previous',earlier.fresh-later.fresh)
    discrepancy(c,'cache',cache_error)
    for k,t in [('growth',delta_error),('cache',cache_error),('fresh',fresh_error)]:
        if abs(t)>128:
            c[k+'_outlier_fresh']+=later.fresh
            c[k+'_outlier_err']+=abs(fresh_error)
    return c
