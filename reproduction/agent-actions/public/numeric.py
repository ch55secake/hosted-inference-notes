"""Numerical rescoring of public submissions for studies 74 and 75.

Accepts one already-screened main episode per JSON line. See README.md in
this folder for the schema. No paths, timestamps of origin, archived text,
actions, grades, downloads or provider credentials enter the calculation.
"""
from pathlib import Path
from collections import Counter, defaultdict
import sys, json, statistics as st
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'grouping'),str(ROOT/'retention')]
from panels import Decision,Point,score
from port import adjusted
from window_cost import Step,screen,units,saving,bounds,SHORT,LONG
from choices import chain,at,extrema,fixed_check,RULES

def require(flag):
    if not flag:raise ValueError('invalid episode or comparison')

def parse(line):
    name,key,common,rows=json.loads(line)
    require(name in ('sonnet_56','opus_56','astra_63'))
    require(type(key) is int and 0<=key<2**31 and type(common) is bool)
    require(type(rows) is list and 1<=len(rows)<=4096)
    data=[];clock=[]
    for i,row in enumerate(rows):
        require(type(row)is list and len(row)==12)
        require(all(type(n)is int and 0<=n<=2**53-1 for n in row[:8]+row[-1:]))
        require(all(type(x)is bool for x in row[8:11]))
        stamp,write=row[0],row[-1]
        decision=Decision(*row[1:-1])
        require((i>0 or (not decision.contiguous and not stamp)) and write<=decision.new)
        require(decision.known_read or (decision.cached==0 and name=='astra_63'))
        require(name!='astra_63' or stamp==0)
        require(not clock or clock[-1].event<=stamp)
        data.append((decision,write))
        clock.append(Step(stamp,decision.prompt,decision.cached,write,decision.output))
    return name,key,common,data,clock

def alert(tables,name,task,common,data):
    out=defaultdict(Counter)
    c=out['scope'];c.update(jobs=1,calls=sum(z.tools for z,_ in data))
    for j,(cur,write) in enumerate(data):
        c.update(steps=1,prompt=cur.prompt,output=cur.output,read=cur.cached,write=write,
                   missing_read=int(not cur.known_read),new=cur.new,nonpositive=int(not cur.prompt),
                   zero_read=int(cur.cached==0),zero_output=int(cur.output==0))
        for t in (4096,8192,16384):
            c[str(t)+'_large']+=cur.new>=t;c[str(t)+'_volume']+=cur.new*(cur.new>=t)
        if not j:continue
        p=Point(data[j-1][0],cur);a=p.before
        if not cur.contiguous:c['interposed']+=1
        elif not a.tools:c['no_calls']+=1
        elif not a.scalar:c['nonscalar']+=1
        elif not(a.prompt and cur.prompt):c['unusable']+=1
        else:
            c['scored']+=1
            q=score(p,dict(adjusted=adjusted(name,p)))
            for k,r in q.items():out[k].update(r)
            tag='large_gap'if a.prompt-cur.cached>=8192 else 'other_gap'
            for label in [tag]+(['read_known']if cur.known_read else ['read_missing']):
                for k in ('standard','adjusted','support','results','sum','previous','growth_standard'):
                    out[label+'_'+k].update(q[k])
            out['support']['prior_read_unknown']+=int(not a.known_read)
            out['support']['missed_before']+=int(not a.known_read and cur.new>=8192)
            out['support']['gap_observed']+=int(cur.known_read and a.prompt-cur.cached>=8192)
    require(c['steps']==sum(c[k]for k in ('jobs','interposed','no_calls','nonscalar','unusable','scored')))
    for suffix in (['','_common']if common else ['']):
        panel=tables[name+suffix][task]
        for k,v in out.items():panel[k].update(v)

def totals(tables):
    answer={}
    for name,per_task in tables.items():
        val=defaultdict(Counter)
        for rows in per_task.values():
            for k,r in rows.items():val[k].update(r)
        c=val['scope'];c['tasks']=len(per_task)
        sens={}
        for k,v in val.items():
            if '8192_tp'not in v or k.count('_')>1:continue
            stats={}
            for m,d in [('8192_tp','8192_large'),('8192_tp','8192_flag'),('8192_taken','8192_volume')]:
                pairs=[(t[k][m],t[k][d])for t in per_task.values()]
                omit=[(v[m]-a)/(v[d]-z)for a,z in pairs if v[d]>z]
                if omit:
                    stats[m+d]=dict(omit=[round(f(omit),7)for f in (min,max)],
                         equal=round(st.mean(a/z for a,z in pairs if z),7),tasks=sum(z>0 for a,z in pairs))
            sens[k]=stats
        require(c['scored']==val['support']['n'])
        answer[name]=dict(totals=val,sensitivity=sens)
    return answer

def duration(name,raw,table):
    times=[r.event for r in table]
    ordered=all(x<=y for x,y in zip(times,times[1:]))
    data=defaultdict(Counter)
    c=data['scope']
    c.update(jobs=1,steps=len(table),unordered=int(not ordered))
    for r in table:
        c.update(read=r.read,write=r.write,ordinary=r.ordinary,output=r.output,prompt=r.prompt,
                 base20=r.baseline,zero_read=r.read==0)
    c['initial_write']=table[0].write
    prior=set([table[0].read]);after=False
    weights=defaultdict(list)
    for i in range(1,len(table)):
        a,b=table[i-1:i+1]
        p=Point(raw[i-1][0],raw[i][0])
        age=b.event-a.event;growth=b.prompt-a.prompt;gap=a.prompt-b.read;high=gap>=8192
        w=b.weight(a);w2=b.weight(a,2)
        approx=adjusted(name,p)-2
        held=p.eligible and growth>=0
        narrow=held and abs(approx-growth)<=1024
        for key,v in dict(wide=w,offset=w2,held=w*held,narrow=w*narrow).items():weights[key].append(v)
        category='negative'if age<0 else 'short'if age<=SHORT else 'eligible'if age<=LONG else'older'
        ds=Counter(n=1,drop=int(high),read=b.read,write=b.write,new=b.prompt-b.read,ordinary=b.ordinary,
            shrink=int(growth<0),nonpositive=int(growth<=0),equal=int(growth==0),prev_output=a.output,
            output=b.output,prior_prompt=a.prompt,prompt=b.prompt,adjacent=int(p.after.contiguous),alarm=int(p.eligible),
            seen_read=int(b.read in prior),initial_read=int(b.read==table[0].read),previous_break=int(after),
            past_write=a.write,less20=int(b.read*5<a.prompt),cap=w,offset=w2,held=w*held,narrow=w*narrow,
            gap=max(0,gap),age_300=int(age>=300000),age_3600=int(age>=LONG),nonshrinking=int(growth>=0))
        for tag in ('all',category,('drop'if high else 'regular'),category+('_drop'if high else'_regular'),
                    ('eligible_forecast'if p.eligible else'outside_forecast')+('_drop'if high else'_regular')):
            data[tag].update(ds)
        prior.add(b.read);after=high
    if len(table)<2:
        for k in ['wide','offset','held','narrow']:weights[k]=[]
    if ordered:
        check=screen(table)
        require(check['base20']==c['base20'])
    for k,row in weights.items():
        z=data['clock_'+k]
        z['cap']=sum(row)
        if not ordered:z['unordered']=sum(row);continue
        for lag in (None,5000,30000,120000):
            tag=''if lag is None else 's'+str(lag//1000)+'_'
            vs=bounds(times,row,lag)
            z.update({tag+l:n for l,n in vs.items()})
            if k=='wide'and not tag:
                for field in vs:require(vs[field]==check[field])
        for t in (-1000,1000):
            vals=bounds(times,row,None,SHORT+t,LONG+t)
            z.update({('minus_'if t<0 else 'plus_')+x:y for x,y in vals.items()if x in ('point','lo','hi')})
        require(z['point']==(data['eligible']['cap'if k=='wide'else k]))
        for label in ['cap','lo','point','hi']:
            diff=saving(c['write'],z[label])
            z[label+'_better']+=int(diff>0)
            z[label+'_oracle20']+=max(0,diff)
    return data
def stats(panels):
    var=defaultdict(lambda:defaultdict(Counter));out=defaultdict(Counter)
    for task,t in panels:
        for k,v in t.items():
            var[task][k].update(v);out[k].update(v)
    m=out['scope'];m['tasks']=len(var)
    require(out['all']['n']+m['jobs']==m['steps']and m['initial_write']+out['all']['write']==m['write'])
    require(m['base20']==units(m['ordinary'],m['read'],m['write'],m['output']))
    require(m['unordered']==0)
    summary={}
    for key in ['wide','offset','held','narrow']:
        label='clock_'+key;z=out[label]
        for n in ['cap','lo','point','hi']:
            d=saving(m['write'],z[n]);total=m['base20']
            points=[(saving(t['scope']['write'],t[label][n]),t['scope']['base20'])for t in var.values()]
            leave=[(d-x)/(total-y)for x,y in points if total>y]
            summary[key+'_'+n]=dict(delta20=d,fraction=round(d/total,8),positive_tasks=sum(int(x>0)for x,_ in points),
                enough=sum(int(10*x>=y)for x,y in points),oracle20=sum(max(0,x)for x,_ in points),
                equal=round(st.mean(x/y for x,y in points),8),drop=[round(f(leave),8)for f in [min,max]] if leave else [])
    return dict(totals=out,sensitivity=summary)

def switching(name,items,data):
    times=[r.event for r in data]
    seq=[Point(a[0],b[0])for a,b in zip(items,items[1:])]
    wide=[r.weight(a)for a,r in zip(data,data[1:])]
    narrow=[w if p.eligible and p.growth>=0 and abs(p.growth+2-adjusted(name,p))<=1024 else 0
                for p,w in zip(seq,wide,strict=True)]
    base=sum(m.baseline for m in data)
    stats=defaultdict(Counter);stats['scope'].update(steps=len(data),jobs=1,base20=base)
    for rule in RULES:
        policy=chain(data,rule)
        for variant,weights in [('wide',wide),('narrow',narrow)]:
            c=stats[variant+'_'+rule]
            c.update(at(data,weights,policy,times))
            for lag,key in [(5000,'5'),(30000,'30'),(120000,'120'),(None,'free')]:
                a,b=extrema(data,weights,policy,lag)
                if rule in ('always','elapsed','after'):
                    require((a,b)==fixed_check(data,weights,policy,lag))
                require(a<=c['difference20']<=b)
                c['lo'+key]+=a;c['hi'+key]+=b
            c['oracle20']+=max(0,c['difference20'])
            c['enough']+=10*c['difference20']>=base
            c['charged']+=c['writes']*15+c['forfeit']*39
    return stats
def combine(items):
    tall=defaultdict(Counter);tasks=defaultdict(lambda:defaultdict(Counter))
    for t,rows in items:
        for tag,v in rows.items():tall[tag].update(v);tasks[t][tag].update(v)
    b=tall['scope'];b['tasks']=len(tasks);den=b['base20']
    results={}
    for tag,c in tall.items():
        if tag=='scope':continue
        x=c['difference20'];z=39*c['convert'];need=c['charged']
        require(x==z-need)
        vl=[(v[tag]['difference20'],v['scope']['base20'])for v in tasks.values()]
        leave=[(x-m)/(den-n)for m,n in vl if den>n];same=[m/n for m,n in vl]
        results[tag]=dict(original=round(x/den,8),half=round((z*.5-need)/den,8),
             three_quarters=round((z*.75-need)/den,8),half_cost=round((x+.5*39*c['forfeit'])/den,8),
             required=round((den*.1+need)/z,8)if z else None,zero=round(need/z,8)if z else None,
             better=sum(p>0 for p in same),ten=sum(p>=.1 for p in same),equal=round(st.mean(same),8),
             leave=[round(f(leave),8)for f in [min,max]]if leave else [],
             bounds={k:[round(c[v+k]/den,8)for v in ['lo','hi']]for k in ['5','30','120','free']})
    return dict(totals=tall,sensitivity=results)

def replay(lines):
    tables=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    clocks=defaultdict(list)
    changes=defaultdict(list)
    for line in lines:
        require(0<len(line)<(4<<20))
        name,key,common,items,data=parse(line)
        alert(tables,name,key,common,items)
        if name=='astra_63':continue
        first=duration(name,items,data)
        second=switching(name,items,data)
        for label in [name]+([name+'_common']if common else []):
            clocks[label].append((key,first))
            changes[label].append((key,second))
    require(tables)
    return {'public-alert':totals(tables),
            'retention':{k:stats(v) for k,v in clocks.items()},
            'change-field':{k:combine(v) for k,v in changes.items()}}

def compare(data):
    for k,d in data.items():
        measured=json.loads((ROOT/'aggregate'/(k+'.json')).read_bytes())
        require(json.dumps(d,sort_keys=True)==json.dumps(measured,sort_keys=True))

if __name__=='__main__':
    try:
        require(__debug__ and sys.argv[1:]in ([],['--check']))
        source=iter(lambda:sys.stdin.buffer.readline(4<<20),b'')
        data=replay(source)
        if sys.argv[1:]:
            compare(data)
            print('Public alert, duration and policy comparisons match.')
        else:print(json.dumps(data,sort_keys=True,allow_nan=False))
    except Exception:
        sys.stderr.write('Unsupported counters or comparison mismatch. See public/README.md.\n')
        raise SystemExit(2)
