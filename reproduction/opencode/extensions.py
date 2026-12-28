"""Check numerical supplements covering grades, timing, source evidence and predictions."""
from pathlib import Path
import csv, json
R=Path(__file__).resolve().parent
D=R/'data'
def read(name):
    with (D/(name+'.csv')).open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))
def data(name):return json.loads((D/(name+'.json')).read_bytes())
def ok(value,why='inconsistent supplement'):
    if not value:raise ValueError(why)
def total(rows,key):return sum(int(x[key]) for x in rows)
def main():
    grade=data('grades')
    ok(len(grade)==132 and len({(r['study'],r['order']) for r in grade})==132)
    for phase,size in [('pilot',24),('transfer',36),('excerpts',48),('guide',24)]:
        rows=read(phase)
        g={r['order']:r for r in grade if r['study']==phase}
        ok(set(g)==set(range(1,size+1)) and len(g)==len(rows))
        for x in rows:
            r=g[int(x['order'])]
            ok((r['task'],r['arm'],r['passed'],r['tested'],r['repeated'])==
              (x['task'],x['arm'],int(x['passed']),int(x['total']),True))
            ok((r['passed']==r['tested'])==bool(int(x['success'])))
            ok(len(r['misses'])==r['tested']-r['passed'])
        print(phase,len(rows),'assignments, observed checks',total(rows,'passed'),'/',total(rows,'total'))
    ok(total(grade,'tested')==3048)
    staged=data('staged')
    ref={r['task']:int(r['extra']) for r in read('transfer') if r['arm']=='locations'}
    ok(len(staged)==12 and {x['task']:x['addedBytes'] for x in staged if x['matched']}==ref)
    ok(all(0<x['addedBytes']<=384 and x['sourceBytes']<=1048576 and x['files']<=128 for x in staged))
    for m in data('glob').values():
        ok(m['observations']==3394 and m['patterns']==106 and m['rule_disagreements']==0)
        ok(sum(x['agreement'] for x in m['api'].values())==3394)
        ok(m['groups']['both_same_other']['total']==32)
    t=data('render-aggregate')['total']
    c=t['counts']
    ok((c['new_rows'],c['lost_rows'],c['changed'],c['cases'])==(188,0,17,24))
    for col in ['all_hits','all_visible','all_full']:
        ok(t['arms']['original'][col]==t['arms']['revised'][col])
    delta=t['sizes']['after']['raw']['tokens']-t['sizes']['before']['raw']['tokens']
    ok(delta==-87)
    print('Package rendering, added source rows',c['new_rows'],'token difference',delta)
    original=read('rereads')
    for arm in ('addresses','excerpts'):
        rows=[r for r in original if r['condition']==arm]
        ok(len(rows)==12 and total(rows,'selected')==2805 and total(rows,'ranges')==33)
        for r in rows:
            ok(int(r['unique_reads'])+int(r['selected'])-int(r['duplicate'])==int(r['together']))
        print(arm,'read overlap with selection',total(rows,'duplicate'),'read rows',total(rows,'unique_reads'),
              'whole decisions',total(rows,'whole_decisions'))
        if arm=='excerpts':ok(total(rows,'duplicate')==709 and total(rows,'whole_decisions')==0)
    clock=data('interval-audit')
    ok(clock['all_sessions']==84 and clock['all_assistant_span_overlaps']==0)
    for phase in ('transfer','excerpts','guide'):
        timing=read(phase+'-intervals')
        base={(r['task'],r['arm']):r for r in read(phase)}
        ok(len(timing)==len(base))
        for r in timing:
            a=base.pop((r['task'],r['arm']))
            for keys,expected in [(('wait_ms','stream_ms','finish_ms'),r['total_step_ms']),
                                  (('lookup_ms','edit_ms','reply_ms','other_ms'),r['total_step_ms']),
                                  (('lookup_steps','edit_steps','reply_steps','other_steps'),a['steps'])]:
                ok(sum(int(r.get(k,0) or 0) for k in keys)==int(expected))
            ok(abs(float(r['total_step_ms'])+float(r['residual_ms'])-1000*float(a['elapsed_s']))<.01)
        if phase=='guide':continue
        for arm in sorted({r['arm'] for r in timing}):
            subset=[r for r in timing if r['arm']==arm]
            x=clock[phase]['arms'][arm]
            for field in ('lookup_ms','edit_ms','wait_ms','stream_ms','finish_ms'):
                ok(total(subset,field)==x[field])
            print(phase,arm,'lookup seconds',x['lookup_ms']/1000,'edit seconds',x['edit_ms']/1000)
    forecast=data('search-evaluation')
    ok(len(forecast)==40)
    for cap in (2048,4096,8192,16384,32768):
        rows=[r for r in forecast if r['method']=='rank' and r['limit']==cap]
        ok(total(rows,'sessions')==48)
        complete=sum(r.get('strict',0) for r in rows)
        ok(complete==int(cap>=16384))
        if cap==8192:
            ok(sum(r.get('oracle_full',0) for r in rows)==0)
            ok(sum(r.get('opportunities',0) for r in rows)==67)
        print('search cap',cap,'ranked forecasts',sum(r.get('forecasts',0) for r in rows),
              'bytes',sum(r.get('sent_bytes',0) for r in rows),'fully covered next decisions',complete)
    rows=read('guide')
    for arm in ('full','compact'):
        subset=[x for x in rows if x['arm']==arm]
        first=total(subset,'initial')-total(subset,'initial_cache')
        print(arm,'uncached by phase',first,total(subset,'input')-first)
        ok(total(subset,'guide_verified')==len(subset)==12)
    by_task={(r['task'],r['arm']):r for r in rows}
    for p in ['1','2']:
        diffs=[int(by_task[r['task'],'compact']['input'])-int(r['input']) for r in rows if r['arm']=='full' and r['period']==p]
        ok(len(diffs)==6 and sum(diffs)==(-6222 if p=='1' else 75))
        print('full in period',p,'compact minus full',sum(diffs),'of which lower',sum(d<0 for d in diffs))
    print('All supplemental arithmetic passed')
if __name__=='__main__':main()
