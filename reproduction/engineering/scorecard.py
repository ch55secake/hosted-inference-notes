"""Reduce the public counters and trial ledgers to the quantities shown in the reader."""
from pathlib import Path
from collections import Counter
import json,math,sys
ROOT=Path(__file__).resolve().parent
def read(path):
    return json.loads((ROOT/(path+'.json')).read_bytes())
def agg(path):return read('aggregate/'+path)
def independent(path):return read('independent/'+path)
def select(d,keys):return {k:d[k]for k in keys.split()}
def pct(n,d):return round(100*n/d,5)

def history():
    a=agg('frame');v=agg('audit');c=agg('census')
    summary={k:select(entry['totals'],'sessions decisions tools entries users lookup_tools initial_pure_next opening_pure_next fresh cache_read visible reason')
             for k,entry in c.items()}
    base=summary['all']
    assert a['included']==sum(a['counts_by_partition'].values())==v['sessions']==base['sessions']==72
    assert base['tools']==v['tool_events']==49145 and base['decisions']==v['main_decisions']==14556 and v['mismatches']==0
    for left,right in [('long','short'),('dominant','other'),('active','stored')]:
        assert Counter(summary[left])+Counter(summary[right])==Counter(base)
    assert (base['initial_pure_next'],base['opening_pure_next'],summary['long']['decisions'])==(7,23,12859)
    cold=agg('pauses')['primary']['all']['long']
    assert cold['n']==cold['zero']==35 and cold['read']==0
    warm={k:select(z['warm'],'n fresh growth extra residual net_128 net_512 net_2048 over_512 with_previous_visible with_visible_reason')
           for k,z in agg('overlap-budget').items()}
    for r in warm.values():
        assert r['fresh']==r['growth']+r['residual']-r['extra']
    assert (warm['reserved']['n'],warm['reserved']['fresh'],warm['reserved']['residual'])==(10763,25208695,60210)
    return dict(warm=warm,samples=summary,projects=a['projects'],worktrees=a['worktrees'],paused=select(cold,'n fresh sessions projects zero'),
        pause_share=pct(cold['fresh'],base['fresh']),narrow_followups=agg('after-patch')['main']['all']['adjacent_and_review_single'])

def hints():
    r=independent('review52/receipt')
    n=r['flow']['late'];tri=r['other']['later_three']
    assert (n['assigned'],n['ranked'],n['capped'])==(46,45,37)
    counts={key:tri[key+'_three']['strict']for key in ('original','lifted','bm25')}
    assert list(counts.values())==[1,9,8]
    return dict(assigned=n['assigned'],ranked=n['ranked'],capped=n['capped'],hits=counts)

def repetitions():
    data=independent('public/aggregate')
    out={}
    for k,v in data.items():
        row=select(v['all']['main'],'sessions decisions calls bytes prior_row_bytes prior_bytes')
        assert row['sessions']==independent('public/findings')[k]['attempts']
        assert 0<=row['prior_bytes']<=row['prior_row_bytes']<=row['bytes']
        out[k]=dict(**row,naive=pct(row['prior_row_bytes'],row['bytes']),net=pct(row['prior_bytes'],row['bytes']))
    assert sum(v['sessions']for v in out.values())==587
    return out

def checkpoint():
    r=agg('retention')['validation'];d=agg('displacement')['panels']['validation']
    earlier=select(r['actual'],'cuts lines stock_rows anchored_rows last_rows')
    assert list(earlier.values())==[104,2971,138,255,310]
    later=select(d,'stock_edit_rows anchored_edit_rows uncut_edit_rows')
    assert list(later.values())==[2868,2871,2880]
    return dict(before=earlier,by_edit=later,reads=select(r['retained'],'long stock_row_partial'))

def live():
    paths={'55':('continuations',['stock','anchored','last'],[91,87,91]),
           '56':('verification',['manual','choice','attached'],[61,48,49]),
           '57':('code-verification',['manual','choice','attached'],[34,31,30])}
    out={}
    for num,(fn,arms,decisions)in paths.items():
        rows=agg(fn);totals=agg(fn+'-summary')['totals']
        index='label' if num=='55'else 'case'
        count={'55':23,'56':12,'57':6}[num]
        assert len(rows)==3*count and all(v['success']==1 and not v['timeout']for v in rows)
        assert len({(v[index],v['arm'])for v in rows})==len(rows)
        for key in set(v[index]for v in rows):
            members=[v for v in rows if v[index]==key]
            assert sorted(v['period']for v in members)==[1,2,3] and set(v['arm']for v in members)==set(arms)
        scores={}
        for a,n in zip(arms,decisions,strict=True):
            observed=[v for v in rows if v['arm']==a]
            item={}
            for k in 'success assistant tools input cached output reasoning elapsed_s'.split():
                val=sum(v[k]for v in observed)
                assert math.isclose(val,totals[a][k],abs_tol=1e-6), (num,a,k)
                item[k]=round(val,6)
            assert item['assistant']==n and item['success']==count
            assert all(v['input']+v['cached']+v['write_cache']==v['context_total']for v in observed)
            scores[a]=item
        out[num]=dict(tasks=count,attempts=len(rows),arms=arms,totals=scores)
    s=agg('verification-schedule')['summary']['manual']
    assert [s['with_grep'],s['with_grep_smoke'],s['with_smoke']]==[1,8,4]
    out['56']['after_edit']=select(s,'with_grep with_grep_smoke with_smoke')
    assert sum(x['attempts']for x in out.values())==123
    extra=agg('code-second-trials')+agg('code-second-controls')
    tests={}
    for arm in ('before','reference','manual','choice','attached'):
        cells=[r['status']for r in extra if r['final'] and r['arm']==arm]
        assert len(cells)==6 and sum(len(z)for z in cells)==78
        tests[arm]=sum(q=='ok'for v in cells for q in v.values())
    assert list(tests.values())==[12,76,78,78,78]
    out['57']['extra_tests']=tests
    return out

def repairs():
    c=agg('context-copy')
    f=select(c['all'],'matched_files matched_context matched_affected matched_replaced_indent matched_tested')
    assert list(f.values())==[3612,9718,2,3,3607]
    paired=independent('pairedfix/receipt')
    kinds='returned accepted_context_rows stock_raw_context_rows proposed_raw_context_rows proposed_differs_literal'
    controls={k:sum(paired[group][k]for group in ('primary_unique','roles_unique'))for k in kinds.split()}
    assert list(controls.values())==[35,38,23,0,3]
    updated=independent('contextfix/review')
    assert updated['generated']==dict(scenarios=10912,beforeLostContext=9114,afterLostContext=0)
    return dict(history=f,paired=controls,generated=updated['generated'],retries=updated['retries'],tests=updated['tests'])

def placements():
    p=agg('context-copy')['validation']
    q=select(p,'all_updates_audit all_updates_whole_flag all_updates_prefix_flag all_updates_ordered_flag all_updates_effect_flag')
    assert list(q.values())==[917,156,125,83,82]
    land=agg('landmarks')['validation'];a=agg('advisor-field')['validation']
    assert a['witnesses']==a['ambiguous']==land['ambiguous']==101
    assert a['files']==a['unique']+a['ambiguous']==land['files']==2625
    assert land['with_landmark']+land['ordinary']==land['files']
    assert land['land_different']+land['ordinary_different']==land['ambiguous']
    return dict(patches=q,files=a,landmarks=select(land,'with_landmark land_different changed_result formerly_unique_changed'))

def previews():
    c=agg('search-context')['validation'];oracle=agg('search-oracle')['results']['validation']
    copies={str(i):select(Counter(c['costs']['all_'+str(i)]),'events linked requested extra credit complete whole')
            for i in [0,5,10,20,40,80,-1]}
    assert copies['20']==dict(events=1439,linked=1644,requested=6922451,extra=34065973,credit=537728,complete=287,whole=3)
    assert copies['-1']['whole']==oracle['whole']['eligible']==9
    for k,r in oracle.items():
        assert r['gross']-r['optimal']==r['free']+r['duplicates']==r['net']
    return dict(steps=c['flow']['steps'],profiles=copies,oracle=oracle)

def compiler():
    r=read('margins/late-summary')['all'];c=agg('field-margins')['validation']['counts']
    delta=r['diff']['adaptive_three']['bytes']
    assert (delta['base'],delta['cost'],delta['common'])==(100660,74794,65)
    m=r['methods'];w=read('margins/compiler-replay')
    assert w['early']['compiled']+w['late']['compiled']==119
    assert m['eight']['bytes']==w['late']['bytes'] and m['min']['wrong']==19
    assert c['bytes']-c['after_8']==c['saved_8']==81299
    assert c['files']==agg('advisor-field')['validation']['files']
    return dict(fixed=delta,cap8=m['eight'],bare=m['min'],field=select(c,'files bytes after_8 saved_8 smaller_8'),standalone=w)

def clocks():
    p=agg('tool-clocks')['validation'];m=p['batches']['all_multi']
    out={}
    for k in ('patch','read','grep','glob','shell','other'):
        f=p['phases']['all_'+k];q=p['quantiles']['tool_all_'+k]
        assert f['input_ms']+f['called_ms']==f['combined_ms']
        out[k]=dict(**select(f,'n input_ms called_ms combined_ms combined_gt_1000 called_gt_1000'),
                    median={v:q[v]['p50']for v in ('input_ms','called_ms','combined_ms')})
    assert sum(x['n']for x in out.values())==p['flow']['accepted']
    a=out['patch'];review=independent('review62/audit')['validation']['all']
    assert a['median']['called_ms']==11 and a['median']['combined_ms']==11149
    assert a['n']==1969 and a['combined_gt_1000']==1595 and a['called_gt_1000']==0
    assert (review['multi'],review['first_ms'],review['denominator_ms'])==(m['n'],m['first_ms'],p['flow']['total_ms'])
    assert (m['n'],m['first_ms'])==(6796,56275)
    return dict(classes=out,all=p['flow'],
                residual=select(p['batches']['all_any'],'n residual_ms message_ms'),
                batches=select(m,'n tools first_ms input_first_ms all_at_start_ms'),
                patch_input_pct=pct(a['input_ms'],a['combined_ms']),dispatch_pct=pct(m['first_ms'],p['flow']['total_ms']))

def display():
    d=agg('display-replay');r=agg('repeated-target')
    summary={}
    for k,p in d.items():
        a=p['base']
        n=a['records']
        assert n==a['both_exact']==a['forward_exact']==a['reverse_exact']==p['flow']['eligible']
        assert a['forward_positions_correct']+a['forward_positions_wrong']==n
        assert a['forward_literal_correct']+a['forward_literal_declined']==n
        assert a['raw_utf8']-a['display_utf8']==a['lost_utf8']
        assert a['integrity_wire']==n*168
        if k in r:assert r[k]['endpoints']['targets']==n
        summary[k]=select(a,'records affected plus_erased minus_erased signed_nonblank_loss forward_literal_correct forward_literal_declined forward_positions_correct forward_positions_wrong both_exact both_wire integrity_wire lost_wire')
    q=summary['validation']
    assert (q['records'],q['affected'],q['forward_positions_wrong'],q['both_wire'])==(2626,819,789,21590)
    duplicate=select(r['all']['strict_repeated'],'targets operations first last all')
    assert list(duplicate.values())==[4,8,71,11,82]
    return dict(panels=summary,duplicate=duplicate)

def replays():
    main=agg('acp-replay');walk=agg('chronological');test=agg('reentry')
    scope=agg('guard-scope');cost=agg('array-budget')
    storage=agg('replay-storage');reverse=agg('reverse-storage')
    out={}
    for k in ('dev','later','other','validation','all'):
        a=main[k];w=walk[k];t=test[k];u=scope[k];b=cost[k]
        n=a['flow']['panel'];r=a['recovery'];v=t['replay']
        assert a['flow']==u['flow']==b['flow']==t['flow']==storage[k]['flow']==reverse[k]['flow']
        assert r['files']==w['eligibility']['n']==v['n']==n
        def bar(ok,bad,miss,signed):
            assert ok+bad+miss==n and ok<=signed<=ok+bad
            return dict(exact=ok,wrong=bad,absent=miss,signed=signed)
        def guarded(z):return bar(z,0,n-z,z)
        methods={}
        for key in ('live','load','raw_live','raw_load'):
            q=Counter(a[key])
            methods[key]=bar(q['exact'],q['wrong'],q['omitted'],q['exact']+q['same_hunks']+q['same_signed_only'])
        for key,target in [('disk','load'),('raw_disk','raw_load'),('skip','walk'),('stop','stop'),('raw_skip','raw_walk')]:
            x=w[key];rec=bar(x['exact'],x['different'],x['omitted'],x['signed'])
            if target in methods:assert methods[target]==rec
            methods[target]=rec
        assert r['indexed']==v['initial']==w['eligibility']['exact']
        assert v['joined']==r['indexed']+v['disjoint']
        assert v['walk_correct']==w['skip']['exact']
        assert v['initial']<=v['joined']<=v['existing_seeds']<=v['all_seeds']
        assert v['initial']<=v['positional_seeds']<=v['all_seeds']
        assert v['all_seeds']+v['withheld']==n
        for key in ('load_guard','guarded_chain','lossless_chain','indexed'):methods[key]=guarded(r[key])
        for key in ('existing_seeds','positional_seeds','all_seeds'):methods[key]=guarded(v[key])
        x=u['first_16'];charges=b['all']
        assert x['n']==charges['in_prefix'] and charges['stressed']==0
        assert x['tuple_bytes']==charges['tuple_bytes']
        for key in ('live','load'):methods['bounded_'+key]=guarded(x[key+'_verified'])
        assert methods['load']['exact']<=a['recovery']['disk_equal']==methods['raw_load']['exact']
        volume=select(storage[k]['tally'],'stream_splice_deflate generic_deflate plain_deflate steps_with_gap offline_min_deflate final_min_deflate')
        volume.update(select(reverse[k]['total'],'none_rows_z final_rows_z final_verified_z terminal_gap'))
        out[k]=dict(n=n,series=r['paths'],current=r['disk_equal'],methods=methods,
              wrong=select(Counter(a['load']),'same_hunks same_signed_only other_changes'),
              cases=select(w['disk'],'sessions gained_signed lost_signed improved'),
              incremental=select(charges,'calls in_prefix floor_unadjusted actual_ceiling'),
              volume=volume)
    p=out['validation'];q=p['methods']
    assert (p['n'],p['current'],q['live']['exact'],q['load']['exact'],q['load']['wrong'])==(2607,784,2560,766,305)
    assert [q[k]['exact']for k in ('walk','guarded_chain','lossless_chain','indexed','positional_seeds','all_seeds')]==[1309,1259,1308,1360,1438,1473]
    for key in q:
        for parts,total in [(('dev','validation'),'all'),(('later','other'),'validation')]:
            assert Counter(out[parts[0]]['methods'][key])+Counter(out[parts[1]]['methods'][key])==+Counter(out[total]['methods'][key])
    p=independent('publicreplay/aggregate')['groups']['clean']
    pub=select(p['metadata'],'operations files issues')
    pub.update(select(p['methods']['load'],'exact wrong omitted wrong_same_hunks wrong_same_signed_only'))
    assert pub['operations']==pub['exact']+pub['wrong']+pub['omitted']==647
    assert pub['wrong']==pub['wrong_same_hunks']+pub['wrong_same_signed_only']==342
    assert p['methods']['graph']['exact']==p['methods']['raw_walk']['exact']==647
    splits={k:dict(n=walk[k]['eligibility']['n'],fixed=walk[k]['disk']['exact'],
            unverified=walk[k]['skip']['exact'],index=walk[k]['eligibility']['exact']) for k in ('long','short')}
    return dict(panels=out,public=pub,interval=walk['resampling'],split=splits)

def reduce_all():
    return {'51':history(),'52':hints(),'53':repetitions(),'54':checkpoint(),**live(),
            '58':repairs(),'59':placements(),'60':previews(),'61':compiler(),'62':clocks(),
            '63':display(),'64':replays()}
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--check'])
    raw=(json.dumps(reduce_all(),ensure_ascii=True,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    if '--check'in sys.argv:
        assert raw==(ROOT/'scorecard.json').read_bytes()
        print('All fourteen summaries agree with the ledgers and independent receipts.')
    else:sys.stdout.buffer.write(raw)
