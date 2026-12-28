"""Estimate the size of an immediately following tool continuation from OpenCode JSONL.

Needs the pinned local ranks file and tiktoken 0.12.0. No downloads.
Default stdout contains only pooled counts. With --steps it also prints
numeric predictions per eligible step as soon as a step finishes.
This is passive. It never changes a request or stops any operation.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import tokenizer,MAX_LINE,need,_object,_reject
from growth import Counts,Forecast,compare,KNOWN

def fresh_guess(f, method='simple', older=None):
    b=f.previous
    if method=='last':return b.fresh
    if method=='text':return f.result
    if method=='simple':return f.fresh
    need(method in ('two','split','floor','center'))
    if b.regime()!='multiple':return f.fresh
    if method=='two' and (not older or older.regime()!='multiple'):return f.fresh
    gen=b.visible+b.reasoning
    if method=='floor': cached=128*((b.prompt+gen)//128)
    elif method=='center':cached=max(0,128*((b.prompt+gen+64)//128-1))
    else:cached=128*(b.prompt//128+gen//128)
    return b.prompt+f.increment-cached

def bulletin(f):
    conditional=fresh_guess(f,'split')
    return dict(next_prompt=f.previous.prompt+f.increment,increment=f.increment,
                results=f.result,previous_generation=f.previous.visible+f.previous.reasoning,
                framing=f.frame,standard_fresh=f.fresh,conditional_fresh=conditional)

def compare_rule(f,actual,older=None):
    c=Counter(pairs=1,fresh=actual.fresh)
    for mode in ('last','text','simple','two','split','floor','center'):
        guess=fresh_guess(f,mode,older)
        err=guess-actual.fresh
        c[mode+'_exact']+=int(err==0)
        c[mode+'_above128']+=int(abs(err)>128)
        c[mode+'_above1024']+=int(abs(err)>1024)
        c[mode+'_above8192']+=int(abs(err)>8192)
        c[mode+'_sum']+=err
        c[mode+'_absolute']+=abs(err)
        if mode not in ('last','text','simple','split'):continue
        for threshold in (4096,8192,16384):
            key=mode+'_'+str(threshold)
            y=actual.fresh>=threshold;x=guess>=threshold
            c[key+('_tp' if x and y else '_fp' if x else '_fn' if y else '_tn')]+=1
            c[key+'_large']+=y*actual.fresh
            c[key+'_caught']+=(x and y)*actual.fresh
    for level in (100000,200000):
        if f.previous.prompt>=level:continue
        for mode,term in [('results',f.result),('growth',f.increment)]:
            x=f.previous.prompt+term>=level;y=actual.prompt>=level
            key=mode+'_'+str(level)
            c[key+('_tp' if x and y else '_fp' if x else '_fn' if y else '_tn')]+=1
    return c

def read_counts(obj):
    need(type(obj) is dict)
    cache=obj.get('cache',{})
    need(type(cache) is dict)
    counts=Counts(obj['input'],cache.get('read',0),obj['output'],obj.get('reasoning',0),cache.get('write',0))
    need(all(type(x)is int and 0<=x<=2**53-1 for x in
             (counts.fresh,counts.cached,counts.visible,counts.reasoning,counts.written)))
    return counts

def cli(file,count,emit=None):
    """Consume one run per stream. Unrelated sessions cannot be linked."""
    stats=Counter()
    current=None
    finished=set()
    prior=None
    session=None
    while True:
        raw=file.readline(MAX_LINE+1)
        if not raw:break
        need(len(raw)<=MAX_LINE)
        entry=json.loads(raw.decode('utf8'),object_pairs_hook=_object,parse_constant=_reject)
        need(type(entry) is dict and type(entry.get('part')) is dict)
        kind=entry['type'];part=entry['part']
        if session is None:session=entry['sessionID']
        key=part['messageID']
        need(type(session)is str and session and type(key)is str and key)
        need(entry['sessionID']==part.get('sessionID',session)==session)
        if kind=='step_start':
            need(current is None and key not in finished)
            current=key
            ok=True;calls=grep=volume=0
        elif kind=='step_finish':
            need(current==key)
            b=read_counts(part['tokens'])
            if prior and b.usable():
                z=compare(prior,b)
                stats.update(checked=1,growth_exact=z['growth_full_exact'],
                  growth_absolute=z['growth_full_absolute'],standard_exact=z['fresh_full_exact'],
                  standard_absolute=z['fresh_full_absolute'],fresh=b.fresh,
                  conditional_exact=int(fresh_guess(prior,'split')==b.fresh),
                  conditional_absolute=abs(fresh_guess(prior,'split')-b.fresh))
            prior=None
            if b.usable() and ok and calls:
                prior=Forecast(b,calls,grep,volume)
                stats['forecasts']+=1
                if emit:emit(bulletin(prior))
            stats['completed_steps']+=1
            finished.add(current);current=None
        else:
            need(current==key and kind in ('tool_use','text','reasoning'))
            if kind=='tool_use':
                state=part['state']
                if (part.get('tool') not in KNOWN or state.get('status')!='completed'
                    or type(state.get('output'))is not str):
                    ok=False
                elif ok:
                    calls+=1
                    grep+=int(part['tool']=='grep')
                    text=state['output']
                    text.encode('utf8',errors='strict')
                    units=count(text)
                    need(type(units)is int and units>=0)
                    volume+=units
    need(len(finished)>0 or current is not None)
    stats['unfinished']=int(current is not None)
    return stats

def main():
    try:
        need(len(sys.argv)==2 or (len(sys.argv)==3 and sys.argv[2]=='--steps'))
        local=tokenizer(sys.argv[1])
        def emit(x):print(json.dumps(x,sort_keys=True),flush=True)
        stats=cli(sys.stdin.buffer,local,emit if len(sys.argv)==3 else None)
        print(json.dumps(dict(summary=stats),sort_keys=True))
    except (Exception,KeyboardInterrupt):
        sys.stderr.write('Cannot forecast. Check the local ranks and use one ordered run per input.\n')
        return 2
    return 0

if __name__=='__main__':sys.exit(main())
