"""Embed only the published aggregate cells and relative links in an offline reader."""
from pathlib import Path
import html,json,re,sys
D=Path(__file__).resolve().parent
ROOT=D.parent
def read(name):return json.loads((ROOT/'aggregate'/(name+'.json')).read_text())
def take(d,names):return {k:d.get(k,0)for k in names.split()}
def numbers():
    q=read('quotes')
    actions={k:(take(z['totals']['scope'],'generated grouping patches sessions view_delta')|
               take(z['totals']['any_read'],'raw_net json_best json_delta changed'))
             for k,z in q.items()if k in ('reserved','later','other')}
    risk=read('risk')
    risk={k:{t:take(a,'n large tp fp fn volume captured')for t,a in d['metrics'].items()
       if t.split('_')[-1]in ('primary','parts','extended','compact','ordinary_compact','time30','time60','time480','time240')}
       for k,d in risk.items()if k in ('reserved','later','other')}
    risk={k:{t:v for t,v in z.items()if not t.endswith('_compact')or t.endswith('_ordinary_compact')}for k,z in risk.items()}
    models={}
    x=read('public-alert')
    for k in ['sonnet_56','opus_56','astra_63','opencode']:
        if k=='opencode':
            rows=read('forecast')['reserved']['primary']
            base={'standard':rows,'results':rows,'adjusted':rows}
            mapnames=dict(standard='simple_',adjusted='simple_',results='text_')
        else:
            base=x[k]['totals'];mapnames={s:''for s in ['standard','results','adjusted']}
        scale=read('scale-field'if k=='opencode'else'scale-public')[k]['test']
        data={}
        for t in ('4096','8192','16384'):
            for name,prefix in mapnames.items():
                if name=='adjusted'and k=='opencode':continue
                data[name+'_'+t]={n:base[name].get(prefix+t+'_'+('caught'if k=='opencode'and n=='taken'else
                   'large'if k=='opencode'and n=='volume'else n),0)for n in ('tp','fp','fn','volume','taken')}
            for name in ('bytes_plus','tokens_plus'):
                data[name+'_'+t]=take(scale[name+'_'+t],'tp fp fn volume taken')
        models[k]=data
    term={}
    for k,obj in read('change-field').items():
        if k.endswith('_common'):continue
        z=obj['totals']
        term[k]={'baseline':z['scope']['base20']}
        for n,r in z.items():
            if n=='scope':continue
            term[k][n]=take(r,'convert forfeit writes better switch')|take(obj['sensitivity'][n],'equal leave bounds')
    addr=read('address')['reserved']['totals']
    buffers=read('buffers')['reserved']['totals']
    watch=read('watch-inspect')
    speed=read('speed-field')
    price=read('compensation')
    clocks={}
    for k in ('reserved','later','other','dev'):
        a=watch[k]
        b=speed[k]
        clocks[k]=dict(
            clock=take(a,'decisions timed duration_ms incomplete'),
            caps=a['scenarios'],
            stages=b['scenarios'],
            generated=b['totals']['scope']['generated'],
            edit={n:take(z,'turns delta amount gain visible visible_batch half batch delay_group neg_batch')
                for n,z in b['totals'].items()if n!='scope'},
            price=price[k]['scenarios'])
    obs=read('boundary-light')
    observer={k:{mode:obs[k][mode]['summary']for mode in ('bound','estimated','complete')}
        for k in ('reserved','later','other','dev')}
    tests=read('light-baseline')
    conditional={tag:{mode:tests[tag][name]for mode,name in
        [('bound','split'),('estimated','gap'),('complete','full')]}for tag in ('reserved','trials')}
    return dict(actions=actions,risk=risk,models=models,term=term,clocks=clocks,
      observer=observer,conditional=conditional,
      versions=take(addr['reads'],'items native_full coordinate_full moved_full')|
          take(addr['counts'],'native_whole moved_whole all_read_eligible'),
      buffers={n:take(v,'calls bytes upper_ms')for n,v in buffers.items() if n=='all'or n in
         ('lru_64','lru_256','lru_1024','lru_4096','lru_8192')})
def render():
    page=(D/'page.html').read_text()
    data=json.dumps(numbers(),sort_keys=True,separators=(',',':'),ensure_ascii=True)
    assert '<'not in data and '>'not in data
    library=json.loads((D/'library.json').read_text())
    items=[]
    for row in library:
        suffix=row['file']
        assert re.fullmatch(r'[0-9]{2}-[a-z0-9-]+\.pdf',suffix)
        title=html.escape(row['title'])
        note=html.escape(row['note'])
        label=suffix[:2]
        items.append(f'<li><a href="@@PDF@@{suffix}"><b>{label}</b><span><strong>{title}</strong><small>{note}</small></span><i>{row["pages"]} pp. ↗</i></a></li>')
    pdf='papers/pdf/'if (ROOT/'papers/pdf').is_dir()else '../../pdf/'
    page=page.replace('@@LIST@@','\n'.join(items))
    for row in library:
        page=page.replace('@@'+row['file'][:2]+'@@',pdf+row['file'])
    page=page.replace('@@CSS@@',(D/'styles.css').read_text()).replace('@@JS@@',(D/'app.js').read_text())
    page=page.replace('@@DATA@@',data).replace('@@PDF@@',pdf)
    assert '@@' not in page and sum(p['pages']for p in library)==94
    return page.encode()
if __name__=='__main__':
    out=ROOT/'explore.html'
    value=render()
    if sys.argv[1:]==['--check']:
        if out.read_bytes()!=value:raise SystemExit('Explorer differs from local source.')
    elif len(sys.argv)==1:out.write_bytes(value)
    else:raise SystemExit('Use --check to verify, or no arguments to rebuild.')
    print(len(value),'bytes, offline HTML')
