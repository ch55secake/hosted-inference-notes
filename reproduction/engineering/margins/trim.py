"""Trim outer padding without adding a single source row to the supplied patch."""
from core import Block,gaps,layers,Result

def isolate(chunks,starts):
    blocks=[];bounds=[]
    for ch,start in zip(chunks,starts,strict=True):
        ops=ch.ops
        change=[j for j,(op,v) in enumerate(ops)if op!=' ']
        if not change:raise ValueError('missing explicit change')
        b,c=change[0],change[-1]+1
        end=start+sum(op!='+' for op,v in ops[:c])
        blocks.append(Block(start+b,end,tuple(ops[b:c])))
        bounds.append((b,len(ops)-c))
    return tuple(blocks),tuple(bounds)

def trim(src,blocks,bounds,cap=8):
    """Use the pre-existing distances. Small caps allow direct adjacent-state comparison."""
    path=[]
    states=[(0,0,0,0)]
    for gap,layer,(before,after) in zip(gaps(src,blocks)[:-1],layers(src,blocks,cap),bounds,strict=True):
        trace=[]
        next_states=[]
        for s in layer:
            if s.b>before or s.a>after:continue
            pick=min(((cost,length,i) for i,(cost,length,post,need)in enumerate(states)
                      if s.left<=post<=gap-s.b and need<=s.b),default=None)
            if pick is None:continue
            cost,length,i=pick
            trace.append((i,(s.b,s.a)))
            next_states.append((cost+s.price,length+s.a+s.b,s.a,s.right))
        if not next_states:return None
        states=next_states
        path.append(trace)
    cost,length,index=min((c,l,i) for i,(c,l,_,_) in enumerate(states))
    padding=[]
    for trace in reversed(path):
        index,step=trace[index]
        padding.append(step)
    return Result(cost,length,tuple(reversed(padding)))
