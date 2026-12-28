"""Aggregate only the tested combinations used in the fourth view."""
from pathlib import Path
import json
def view(kit):
    def rows(panel):return [json.loads(r) for r in (kit/panel/'fixed/records.jsonl').read_bytes().splitlines()]
    raw=rows('titles')
    stable=rows('retained')
    def totals(a):
        assert len(a)==8
        out=[]
        for follow in [False,True]:
            bodies=[r for v in a for r in v['requests'] if follow or r['phase']=='first']
            title=sum(r['purpose']=='title' for r in bodies)
            recorded=sum(v['follow' if follow else 'first']['title_match'] or
                         v['follow' if follow else 'first'].get('local_match',False) for v in a)
            out.append([len(bodies)-title,title,sum(r['received_bytes'] for r in bodies),recorded])
        return out
    data={}
    for key,repair in [('direct',False),('edit',True)]:
        data[key]={}
        for setting in ['auto','supplied']:
            a=[r for r in raw if r['cell'].startswith('main-') and r['repair']==repair and r['mode']==setting]
            data[key][setting]=totals(a)
    for key,delay in [('fast',0),('slow',.6)]:
        data[key]={}
        for arm in ['standalone','keep','supplied','hook']:
            a=[x for x in stable if x['arm']==arm and x['title_delay']==delay]
            data[key][arm]=totals(a)
    files={}
    for r in raw:
        if not r['cell'].startswith('input-') or r['mode']!='auto':continue
        k=r['cell'].split('-')[-1]
        a,b=[next(x for x in r['requests'] if x['purpose']==v) for v in ['answer','title']]
        flag={'plain':'contains_ticket','source':'source_marker','native':'source_marker','long':'prompt_marker',
              'labels':'range_name','note':'file_ending'}[k]
        assert a[flag]
        v=[a['received_bytes'],b['received_bytes'],b[flag]]
        if k in files:assert v==files[k]
        files[k]=v
    assert len(files)==6
    return {'scenarios':data,'markers':files}
