"""Self-contained explorer of data the reader can inspect or recompute."""
import csv,json,sys,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
KIT=ROOT
def panel(name):
    data=[]
    if name=='guide':
        times={(r['arm'],r['task']):r for r in csv.DictReader((KIT/'data/guide-intervals.csv').open())}
    for r in csv.DictReader((KIT/'data'/(name+'.csv')).open(encoding='utf8')):
        keys='task project language arm'.split()
        fields='success elapsed_s cold_s steps tools input cached output reasoning initial peak_in completed_lookup_only_decisions'.split()
        if name=='excerpts':fields+=['both']
        if name=='guide':
            r['language']=r['project']
            r['project']=r['task'][2:].replace('_',' ').capitalize()
            r['completed_lookup_only_decisions']=times[r['arm'],r['task']]['lookup_steps']
            fields+=['initial_cache']
        data.append({**{k:r[k] for k in keys},**{k:float(r[k]) for k in fields}})
    return data
data={name:panel(name) for name in ('transfer','excerpts','guide')}
if not all(re.fullmatch('[a-zA-Z0-9_. -]{1,128}',row[k]) for rows in data.values() for row in rows for k in ('task','project','language','arm')):
    raise SystemExit('unexpected panel label')
sys.path.insert(0,str(ROOT/'explorer'))
from traffic import view
template=(ROOT/'explorer/template.html').read_text()
template=template.replace('<!--WIREVIEW-->',(ROOT/'explorer/traffic.html').read_text())
template=template.replace('/*__WIRE__*/',json.dumps(view(KIT),separators=(',',':')))
template=template.replace('/*WIRELOGIC*/',(ROOT/'explorer/traffic.js').read_text())
dataset=json.dumps(data,ensure_ascii=True,separators=(',',':')).replace('<',r'\u003c')
article=template.replace('/*__DATA__*/',dataset)
if sys.argv[1:]==['--check']:
    if (KIT/'explore.html').read_text()!=article:raise ValueError('dashboard differs from source data')
    print('Offline page exactly matches the supplied data and templates')
elif len(sys.argv)==2:
    with Path(sys.argv[1]).open('x',encoding='utf8') as output:output.write(article)
else:
    raise SystemExit('Provide a new output filename or --check')
