"""Compare one-step counters in ordered main decisions with linked scalar tool results."""
from __future__ import annotations
from dataclasses import dataclass
from collections import Counter
@dataclass(frozen=True,slots=True)
class Decision:
    prompt:int
    cached:int
    output:int
    tools:int
    searches:int
    octets:int
    text:int
    scalar:bool=True
    contiguous:bool=True
    known_read:bool=True
    @property
    def new(self):
        return self.prompt-self.cached
    def __post_init__(self):
        if not all(type(x)is int and x>=0 for x in
                   (self.prompt,self.cached,self.output,self.tools,self.searches,self.octets,self.text)):
            raise ValueError('counter')
        if self.new<0 or self.searches>self.tools:raise ValueError('bounds')

@dataclass(frozen=True,slots=True)
class Point:
    before:Decision
    after:Decision
    @property
    def outcome(self):return self.after.new
    @property
    def growth(self):return self.after.prompt-self.before.prompt
    @property
    def eligible(self):
        a,b=self.before,self.after
        return bool(b.contiguous and a.tools and a.scalar and a.prompt and b.prompt)
    def guesses(self):
        a=self.before
        g=a.text+a.output+2+8*a.tools+a.searches
        q=(a.octets+2)//4
        return dict(previous=a.new,results=a.text,quarter=q,quarter_out=q+a.output,
                    sum=a.text+a.output,standard=g+3)
def error(x):
    return Counter(error=x,absolute=abs(x),exact=int(x==0),under=int(x<0),
                   near=int(abs(x)<=128),tail=int(abs(x)>1024),huge=int(abs(x)>8192))
def warning(pred,actual,level):
    x,y=pred>=level,actual>=level
    c=Counter(flag=int(x),large=int(y),volume=actual*y,taken=actual*(x and y))
    c[('tp'if y else'fp')if x else ('fn'if y else'tn')]+=1
    return c
def score(p,addon=None):
    a,b=p.before,p.after
    if not p.eligible:raise ValueError('unscored')
    guesses=p.guesses()
    if addon:guesses.update(addon)
    out=dict(support=Counter(n=1,calls=a.tools,octets=a.octets,result=a.text,completion=a.output,
        next_new=b.new,change=p.growth,delta_nonpositive=int(p.growth<=0),
        negative=int(p.growth<0),missing_read=int(not b.known_read),read_zero=int(b.cached==0),
        gap=max(0,a.prompt-b.cached),above=max(0,b.cached-a.prompt),prior_prompt=a.prompt,
        read_near=int(abs(a.prompt-b.cached)<=128),read_covers=int(b.cached>=a.prompt-128),
        next_prompt=b.prompt))
    for k,g in guesses.items():
        e=error(g-b.new)
        for t in (4096,8192,16384):
            e.update({str(t)+'_'+n:v for n,v in warning(g,b.new,t).items()})
        out[k]=e
        if k in ('results','quarter','quarter_out','sum','standard'):
            out['growth_'+k]=error(g-3*int(k=='standard')-p.growth)
    return out
