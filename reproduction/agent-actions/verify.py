"""Recompute portable controls, public edit results and aggregate identities."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import argparse, json, os, shutil, subprocess, sys
ROOT=Path(__file__).resolve().parent

def aggregate(key):
    return json.loads((ROOT/'aggregate'/(key+'.json')).read_bytes())

def manifest():
    inventory=ROOT/'SHA256SUMS'
    if not inventory.is_file():
        raise SystemExit('Use the inventory in a packaged copy.')
    files=set()
    for line in inventory.read_text().splitlines():
        digest,name=line.split('  ',1)
        path=ROOT/name
        assert path.is_file() and path.resolve().is_relative_to(ROOT) and not path.is_symlink()
        assert name not in files and sha256(path.read_bytes()).hexdigest()==digest,name
        files.add(name)
    assert {'explore.html','verify.py','README.md','aggregate/quotes.json'}<=files
    print('Verified',len(files),'file digests')

def values(d,**terms):
    for key,x in terms.items():
        assert d[key]==x,(key,d[key],x)

def arithmetic():
    a=aggregate('address')['reserved']['totals']
    values(a['reads'],items=7081,native_full=170,coordinate_full=196,moved_full=240)
    values(a['counts'],native_whole=1,moved_whole=1,all_read_eligible=73)
    values(aggregate('git-symbolic')['summary']['all']['default'],correct=602,cases=602)
    values(aggregate('git-raw')['summary']['all']['default'],correct=602,cases=602)
    g=aggregate('generation')['reserved']['totals']['estimated']
    values(g,group_exact=8094,group_trials=8097,short_delta=397929)
    for sample,x in [('reserved',11.11),('other',8.90)]:
        q=aggregate('quotes')[sample]['totals']
        s=q['scope'];r=q['any_read']
        def pct(n):return round(n*100/s['generated'],2)
        assert pct(s['grouping']+r['raw_net'])==x
        if sample=='reserved':
            values(s,generated=5362987,grouping=g['short_delta'],patches=1969,view_delta=14162)
            assert pct(s['grouping']+r['json_best'])==9.96
            assert pct(s['grouping']+r['json_delta'])==7.16
            h=aggregate('host-reach')[sample]
            assert h['combined']['delta']==h['totals']['read_group']['delta']+h['totals']['quote']['net']
            assert pct(h['combined']['delta'])==0.19
    c=aggregate('checks')['reserved']['totals']
    values(c['scope'],message_ms=280292307,sessions=47)
    values(c['check'],calls=658)
    values(c['primary'],capped_ms=5398,matched_text=1,calls=4)
    b=aggregate('buffers')['reserved']['totals']
    values(b['all'],calls=6988,bytes=139433395)
    values(b['lru_1024'],calls=2946,upper_ms=211)
    p=aggregate('growth')['reserved']['totals']['primary']
    values(p,pairs=7925,growth_full_exact=7922,growth_full_absolute=3,fresh_full_exact=7017)
    values(aggregate('forecast-live')['trials']['primary'],pairs=723,simple_exact=723)
    values(aggregate('forecast')['reserved']['primary'],simple_8192_tp=418,simple_8192_fp=6,simple_8192_fn=2)
    r=aggregate('risk')
    metrics=r['reserved']['metrics']
    for key,row in metrics.items():
        total=Counter(r['later']['metrics'][key])
        total.update(r['other']['metrics'][key])
        assert total==Counter(row)
        if key=='events':continue
        assert row['n']==sum(row.get(k,0) for k in ('tp','fp','tn','fn'))
        assert row['large']==row.get('tp',0)+row.get('fn',0)
        assert row['flagged']==row.get('tp',0)+row.get('fp',0)
        assert row['captured']+row['missed']==row['volume']
    values(metrics['8192_primary'],tp=418,fp=11,n=11077,large=734)
    values(metrics['8192_time480'],tp=544,fp=13,fn=190,volume=16608788,captured=12424744)
    values(metrics['8192_extended'],tp=578,fp=13)
    values(aggregate('early')['main'],n=96,exact=96,http=96)
    obs=aggregate('observer')
    assert all(v['same_events'] and v['requests']==v['equal'] for v in obs.values())
    assert sum(v['equal']for v in obs.values())==88 and sum(v['estimates']for v in obs.values())==30
    values(aggregate('threshold')['reserved']['summary']['8192'],matches=7925,full=1771,unknown=0)
    transfer=aggregate('public-alert')
    sizes={'sonnet_56':200,'opus_56':187,'astra_63':200}
    for name,jobs in sizes.items():
        data=transfer[name]['totals']
        values(data['scope'],jobs=jobs)
        for level in (4096,8192,16384):
            t=str(level)+'_'
            cells=data['standard']
            for method in ('standard','adjusted','results'):
                x=data[method]
                assert x[t+'volume']==cells[t+'volume'] and 0<=x[t+'taken']<=x[t+'volume']
                assert sum(x.get(t+k,0)for k in ('tp','fp','fn','tn'))==data['scope']['scored']
            for key in ('bytes_plus','tokens_plus'):
                row=aggregate('scale-public')[name]['test'][key+'_'+str(level)]
                assert row['volume']==cells[t+'volume'] and row['n']==data['scope']['scored']
    ref=aggregate('retention')
    for name,obj in aggregate('change-field').items():
        base=obj['totals']['scope'];counts=ref[name]['totals']
        values(counts['scope'],**base)
        m=counts['scope']
        assert base['base20']==20*m['ordinary']+25*m['write']+m['read']+100*m['output']
        for policy,row in obj['totals'].items():
            if policy=='scope':continue
            d=obj['sensitivity'][policy]
            cap=39*row['convert']
            charge=39*row['forfeit']+15*row['writes']
            delta=cap-charge
            assert delta==row['difference20'] and charge==row['charged']
            for tag,k in [('original',1),('half',.5),('three_quarters',.75)]:
                assert d[tag]==round((cap*k-charge)/base['base20'],8)
            if cap:assert d['required']==round((.1*base['base20']+charge)/cap,8)
            prior=(delta,delta)
            for lag in ('5','30','120','free'):
                low,high=row['lo'+lag],row['hi'+lag]
                assert low<=prior[0]<=prior[1]<=high
                assert d['bounds'][lag]==[round(z/base['base20'],8)for z in (low,high)]
                prior=(low,high)
            if policy.endswith('_always'):
                assert row['convert']==counts['clock_'+policy.split('_')[0]]['point']
                assert row['writes']==m['write']
    clocks=aggregate('watch-inspect')
    assert clocks['independent_integrals']==1830
    watches=aggregate('watch-field')
    speed=aggregate('speed-field')
    costs=aggregate('compensation')
    for key in ('reserved','later','other','dev'):
        w=clocks[key]
        b=w['duration_ms']
        v=watches[key]['totals']
        q=speed[key]
        s=q['totals']['scope']
        h=costs[key]
        assert h['checked_sums']==30 and h['worst_difference_us']<1
        assert b==s['duration']==h['duration_ms']==v['scope']['message']
        assert b==s['first']+s['after']+s['post']
        assert s['post']==s['lost_post']+s['tail']+s['residual']
        assert s['fitted']+w['incomplete']==w['timed']==h['decisions']
        assert w['scenarios']['all_tools']['maximum_ms']==s['tail']
        for name,c in w['scenarios'].items():
            assert c['maximum_ms']<=min(c['budget_ms'],s['tail'])
            bycap=sorted((int(i),a)for i,a in c['gain_by_cap_ms'].items())
            px=py=0
            u,vv=c['positive'],1
            for x,y in bycap:
                assert py<=y<=c['maximum_ms']
                assert (y-py)*vv<=u*(x-px)
                u,vv=y-py,x-px
                px,py=x,y
                threshold=c['minimum_integer_ms']
                assert (10*y>=b)==(threshold is not None and x>=threshold)
            if name not in ('watch_word','direct_interval'):continue
            row=v.get('watch' if name=='watch_word'else 'plain',Counter())
            assert c['maximum_ms']==row['gain_ms'] and c['calls']==row['calls']
            assert 0<=row['low']<=row['ind']<=row['high']<=c['maximum_ms']
        for name,d in q['scenarios'].items():
            for pct in (10,20,100):
                assert abs(d['gain_ms'][str(pct)]-s[name+'_'+str(pct)])<.001
            assert d['target_ppm']-1 < d['target_fraction']*1e6 <= d['target_ppm']
        prev=aggregate('quotes')[key]['totals']
        units=prev['scope']['grouping']+prev['any_read']['raw_net']
        both=q['totals']['free']
        assert s['generated']==prev['scope']['generated'] and units==both['delta']==h['units']==h['changed_units']
        assert abs(both['amount']-both['lag']-both['batch'])<.001
        assert both['batch']<=both['late']<=both['gain']<=both['early']<=both['amount']
        for k,entry in [('all','gain'),('visible','visible'),('all_batch','batch'),('visible_batch','visible_batch')]:
            assert abs(h['scenarios'][k]['gain_ms']['1000000']-both[entry])<.001
        for row in h['scenarios'].values():
            for x,delta in row['gain_ms'].items():
                assert (delta*10>=b)==(int(x)>=row['minimum'])
    w=clocks['reserved']['scenarios']
    values(w['all_tools'],calls=37190,maximum_ms=86442334,minimum_integer_ms=40289)
    assert w['all_tools']['gain_by_cap_ms']['30000']==23578738
    values(w['direct_interval'],calls=115,maximum_ms=2578233,minimum_integer_ms=None)
    values(costs['reserved']['scenarios']['all'],minimum=2457956)
    values(costs['reserved']['scenarios']['us'],minimum=55524)
    values(speed['reserved']['concentration']['free']['gain'],fraction=.04128698)
    observer_checks()


def observer_checks():
    q=aggregate('boundary-light')
    v=aggregate('boundary-field')
    controls=aggregate('light-baseline')
    schedules=aggregate('timing-warnings')
    field=aggregate('boundary-first')
    client=aggregate('boundary-host')
    assert len(client)==12
    assert all(d['identical']==d['equal_json']==d['requests']==7 and d['same_tools']==d['title']==1 for d in client.values())
    totals=Counter()
    for row in client.values():totals.update(row)
    values(totals,primary=72,requests=84,replay=10,alerts=26,summary=10,tool=8,resumed=7,estimated=1)
    for name,entry in aggregate('boundary-client').items():
        assert all(client[name][k]==n for k,n in entry.items())
    assert aggregate('boundary-gaps')['reserved']['total']==24
    for panel,parts in q.items():
        for mode in ('bytes','complete','estimated','bound'):
            summary=parts[mode]['summary']
            for name,d in summary.items():
                assert d['n']==sum(d[t]for t in ('tp','fp','fn','tn'))
                assert d['large']==d['tp']+d['fn'] and d['flagged']==d['tp']+d['fp']
                assert 8192*d['tp']<=d['captured']<=d['volume']
                if panel=='reserved':
                    assert all(d[k]==sum(q[z][mode]['summary'][name][k] for z in ('later','other'))for k in d)
            for k in ('flagged','tp','fp','captured'):
                assert summary['strict'][k]==sum(summary[tag][k]for tag in ('tool','after_compaction','resumed'))
                assert summary['with_system'][k]==summary['strict'][k]+summary['extra_system'][k]
            if mode!='bytes':
                compare=controls[panel][{'complete':'full','estimated':'gap','bound':'split'}[mode]]
                assert summary['tool']['tp']==compare['tp']
                assert summary['tool']['captured']==compare['taken']
        if panel!='trials':
            assert v[panel]['implemented']==field[panel]['implemented']
            for name,tag in [('strict','implemented'),('with_system','secondary'),('extra_system','additional')]:
                assert all(v[panel][tag][k]==n for k,n in parts['complete']['summary'][name].items())
    for k,tp,fp in [('bound',485,10),('estimated',519,13),('complete',528,12)]:
        values(q['reserved'][k]['summary']['strict'],n=11077,large=734,tp=tp,fp=fp)
    assert controls['rules']['gap']==[211,9862]
    values(controls['reserved']['gap'],n=7925,tp=409,fp=7,above_formula=3,below_formula=11)
    values(controls['trials']['gap'],n=723,tp=62,fp=2)
    for key,d in schedules.items():
        assert d['bytes']==3613922 and d['cases']==controls[key]['full']['n']
        for name,row in d['totals'].items():
            rule={'split':'split','estimate':'gap'}.get(name,'full')
            base=controls[key][rule]
            values(row,alerts=base['flag'],higher=base['above_formula'],lower=base['below_formula'])
            assert len(row['cpu_us'])==len(row['elapsed_us'])==5
    other=aggregate('public-alert')
    for name,d in aggregate('light-transfer').items():
        for tag in ('tp','fp','tn','fn','volume','taken','large'):
            assert d['full'].get(tag,0)==other[name]['totals']['standard'].get('8192_'+tag,0)
    modules='warn.ts boundary.mjs light.mjs next-input.mjs o200k.mjs threshold.mjs'
    assert sum((ROOT/'grouping'/f).stat().st_size for f in modules.split())==13403
    print('Aggregate comparisons for 65–78 agree')

SUITES={
    'grouping/test_contrast':'test-contrast',
    'waits/test_budget':'test-budget','waits/test_export':'test-export',
    'waits/test_phases':'test-phases','waits/test_changes':'test-changes',
    'public/test_numeric':'test-numeric',
    'lineage/test_align':'line-tests','lineage/extremes':'extreme-tests',
    'lineage/test_bounds':'test-bounds','lineage/test_frontier':'test-frontier',
    'lineage/pending':'pending','lineage/recover':'recover',
    'grouping/test_calls':'test-calls','grouping/test_replies':'test-replies',
    'grouping/transfer':'transfer-tests','grouping/test_panels':'test-panels',
    'grouping/test_risk':'test-risk','quotes/tests':'quote-tests',
    'checks/test_replay':'test-schedule','pages/test_service':'test-service',
    'retention/test_window':'test-window','retention/test_choices':'test-choices'
}

def command(argv,stdin=b''):
    v=subprocess.run(argv,cwd=ROOT,input=stdin,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=360)
    if v.returncode!=0 or v.stderr:
        raise SystemExit(f'{Path(argv[1 if argv[1].endswith(".mjs") else 2]).name} returned {v.returncode}\n'
                         +v.stderr.decode(errors='replace')[-650:])
    return v.stdout

def py(name,*args,site=False,stdin=b''):
    return command([sys.executable,'-IB' if site else '-ISB',name+'.py',*args],stdin)

def main():
    if not __debug__ or sys.version_info<(3,11):raise SystemExit('Use Python 3.11 or later with assertions enabled.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--git',action='store_true',help='Include git merge-file controls')
    p.add_argument('--wire',action='store_true',help='Include compression.zstd on Python 3.14+')
    p.add_argument('--node',metavar='EXECUTABLE',help='Include the ECMAScript checks')
    p.add_argument('--ranks',type=Path,help='Use a local dictionary and installed tiktoken 0.12.0')
    p.add_argument('--no-manifest',action='store_true',help='Skip inventory checks in an edited working copy')
    o=p.parse_args()
    if not o.no_manifest:manifest()
    arithmetic()
    print(py('explorer/build','--check').decode().strip())
    for path,expected in SUITES.items():
        assert json.loads(py(path))==aggregate(expected),path
        print('OK',path,flush=True)
    for script,fixture in [('budget','example.jsonl'),('changes','change-example.jsonl'),
                           ('phases','phase-example.jsonl'),('inspect_export','export.json')]:
        report=json.loads(py('waits/'+script,stdin=(ROOT/'waits'/fixture).read_bytes()))
        assert report['duration_ms']==20000
    print('Four timing examples agree')
    episode=b'[[0,10000,0,10000,100],[330000,12000,0,12000,200]]\n'
    values(json.loads(py('retention/window_cost',stdin=episode)),base20=580000,lo=0,point=10000,hi=10000,point_difference20=60000)
    if o.git:
        assert json.loads(py('lineage/test_conflicts'))==aggregate('test-conflicts')
        x=json.loads(py('lineage/git_control'))
        assert x['summary']==aggregate('git-symbolic')['summary']
        print('Git control agrees',x['version'])
    if o.wire:
        if sys.version_info<(3,14):raise SystemExit('Wire checks need Python 3.14+ with compression.zstd.')
        assert json.loads(py('pages/test_service','wire'))==aggregate('test-wire')
        from compression import zstd
        a=json.loads(py('pages/ordinary'))
        if a!=aggregate('ordinary'):
            print('Compression byte counts vary by library. Local zstd',zstd.zstd_version_info)
        else:print('All sample stream byte counts match')
    ranks=[str(o.ranks.resolve(strict=True))] if o.ranks else []
    for script in ('audit','forecast'):
        expected=aggregate('test-'+script)|{'local_tokenizer':bool(ranks)}
        assert json.loads(py('grouping/test_'+script,*ranks,site=bool(ranks)))==expected
        if ranks:
            fixture=ROOT/'grouping'/('example.jsonl'if script=='audit'else'forecast-example.jsonl')
            z=json.loads(py('grouping/'+script,*ranks,site=True,stdin=fixture.read_bytes()))
            if script=='audit':assert z['eligible']==z['exact']==2 and z['observed']==z['predicted']==85
            else:values(z['summary'],forecasts=1,checked=1,standard_exact=1,growth_exact=1)
    if o.node:
        node=shutil.which(o.node)
        if not node:raise SystemExit('Provide an installed Node executable.')
        node=str(Path(node).resolve())
        assert json.loads(command([node,'grouping/test_boundary.mjs']))==aggregate('test-boundary')
        for script in ('next','threshold','light'):
            expected=aggregate('test-'+script)|{'local_tokenizer':bool(ranks)}
            assert json.loads(command([node,'grouping/test_'+script+'.mjs',*ranks]))==expected
        if ranks:
            records=py('grouping/generate_cases',*ranks,site=True)
            values(json.loads(command([node,'grouping/crosscheck.mjs',*ranks],records)),records=3020,different=0,refused=0)
            print('Python and JavaScript agree on 3,020 generated inputs')
    print('Portable checks passed. No provider, agent client or historical command was invoked.')
if __name__=='__main__':main()
