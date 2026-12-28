"""Observed service overlap and repeated validation. Reads anonymous JSONL only.

One object per assistant decision. A location change clears predecessor state.
Times are integer milliseconds and all opaque keys are positive integers.
    {"time":[1,2,30,80],"before":1,"after":1,
     "tools":[{"time":[5,7,75],"key":1,"check":true,"exit":0,
               "background":false,"display":1}]}
A tool without key is an unselected sibling. 'check' is a lexical input flag.
Use null for unknown time or unavailable snapshots, exits and displays.
No authorization, command replay, model access or use of source data.
"""
import json,sys
from collections import Counter,defaultdict

def require(ok):
    if not ok:raise ValueError("invalid input")
def ticks(v,n):
    return (type(v)is list and len(v)==n and all(type(a)is int and a>0 for a in v)
            and all(x<=y for x,y in zip(v,v[1:])))
def identity(x):
    if x is not None:require(type(x)is int and x>0)
    return x

def reductions(clock,times,take):
    """In-batch opportunity. Treat the post-tool residual as fixed."""
    require(ticks(clock,4)and all(ticks(q,3)for q in times))
    t,_,s,e=clock
    require(all(t<=x<=b<=s and c<=e for x,b,c in times))
    require(all(type(i)is int and 0<=i<len(times) for i in take))
    ordinary=max([s]+[c for x,b,c in times])
    fast=max([s]+[c for j,(x,b,c) in enumerate(times) if j not in take])
    early=max([fast]+[t+c-b for j,(x,b,c) in enumerate(times) if j in take])
    require(s<=fast<=early<=ordinary<=e)
    return ordinary-fast, ordinary-early

def replay(stream):
    tab=defaultdict(Counter);scope=tab['scope']
    args={};pair={}
    for row in stream:
        if row.get('switched',False):args.clear();pair.clear()
        if 'tools' not in row:
            require(row=={'switched':True});continue
        tools=row['tools'];clock=row.get('time')
        require(type(tools)is list and len(tools)<=1024)
        ends=[q.get('time') for q in tools]
        eligible=ticks(clock,4) and all(ticks(v,3)and q.get('completed',True)is True and
              clock[0]<=v[0]and v[1]<=clock[2] and v[2]<=clock[3] for q,v in zip(tools,ends))
        if ticks(clock,4):scope.update(timed=1,message_ms=clock[-1]-clock[0])
        scope.update(steps=1,fit=eligible)
        x=identity(row.get("before"));y=identity(row.get("after"))
        seen=defaultdict(list);targets=defaultdict(set)
        for i,o in enumerate(tools):
            key=identity(o.get('key'))
            label=o.get('check',False)
            require(type(label)is bool and (key is not None or not label))
            if key is None:continue
            if not eligible:
                seen[key].append(None);continue
            rc=o.get('exit');back=o.get('background',False)
            require((rc is None or type(rc)is int) and type(back)is bool)
            message=identity(o.get('display'))
            success=bool(x and x==y and rc==0 and not back)
            seen[key].append((clock[3],success,rc,message))
            if not label:continue
            def add(label,old=None):
                targets[label].add(i)
                c=tab[label]
                c.update(calls=1,service_ms=ends[i][2]-ends[i][1])
                if old:
                    end,good,last,view=old
                    comparable=rc is not None and last is not None
                    c.update(comparable_exit=comparable,changed_exit=comparable and rc!=last,
                             matched_text=message is not None and message==view)
            add('check')
            old=args.get(key)
            if old and old[0]<=clock[0]:add('args',old)
            old=pair.get((x,key))if x else None
            if old and old[0]<=clock[0]:
                add('same_snapshot',old)
                if old[1]:
                    add('primary',old)
                    if success and message is not None and old[3]==message:add('same_reply',old)
        for label,take in targets.items():
            saved,early=reductions(clock,ends,take)
            tab[label].update(decisions=1,positive=saved>0,upper_ms=saved,early_ms=early)
        for k,values in seen.items():
            args[k]=values[0] if len(values)==1 else None
            if x:pair[x,k]=args[k]
    return tab
def main():
    try:
        def lines():
            for line in sys.stdin.buffer:
                require(len(line)<=1<<20)
                yield json.loads(line)
        tab=replay(lines())
    except (Exception,KeyboardInterrupt):
        sys.stderr.write("Unsupported anonymous record.\n")
        return 2
    print(json.dumps(tab,sort_keys=True))
    return 0
if __name__=='__main__':sys.exit(main())
