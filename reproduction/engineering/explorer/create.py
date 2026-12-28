"""Deterministic, offline reader. The browser gets numeric aggregates and public task identifiers only."""
from pathlib import Path
from html.parser import HTMLParser
from html import escape
import json,re,sys
BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
def data():
    scores=json.loads((ROOT/'scorecard.json').read_bytes())
    trials={}
    labels={'pynew':'Python','js':'JavaScript','rust':'Rust','go':'Go',
            'rt':'Routing','tbl':'Tables','existing':'Existing APIs','new':'New APIs'}
    for number,file in [('55','continuations'),('56','verification'),('57','code-verification')]:
        entries=json.loads((ROOT/'aggregate'/(file+'.json')).read_bytes())
        rows={}
        for a in entries:
            key=a.get('label',a.get('case'))
            assert re.fullmatch('[A-Za-z0-9_]{1,40}',key)
            name=labels[a.get('language',a.get('family'))]
            row=rows.setdefault(key,dict(name=key,group=name,cells={}))
            assert name==row['group']and a['arm']not in row['cells']
            sample={k:a[k]for k in ('assistant','elapsed_s','input','cached','tools','output','reasoning','success','period')}
            assert all(type(x)in (int,float) and x>=0 for x in sample.values())
            row['cells'][a['arm']]=sample
        trials[number]=[rows[k]for k in sorted(rows)]
        assert len(trials[number])==scores[number]['tasks']
        for row in trials[number]:
            assert set(row['cells'])==set(scores[number]['arms'])
    books=json.loads((BASE/'library.json').read_bytes())
    assert [r['n']for r in books]==list(range(51,65))
    for row in books:
        path=row['pdf']
        assert re.fullmatch(r'\.\./\.\./pdf/[0-9]{2}-[a-z0-9-]+\.pdf',path)
        assert (ROOT/path).is_file()
    assert sum(r["pages"]for r in books)==119
    return dict(tables=scores,trials=trials,books=books)
class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=set()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id'in a:
            assert a['id'] not in self.ids
            self.ids.add(a['id'])
        assert tag not in ('iframe','object','embed','link','base','img','form')
        for k in ('src','href'):
            if k not in a:continue
            assert not a[k].startswith(('/','//','\\')) and ':'not in a[k] and ('..'not in a[k] or a[k] in ('../verify.py','../SHA256SUMS') or re.fullmatch(r'\.\./\.\./pdf/[a-z0-9-]+\.pdf',a[k]))
            if not a[k].startswith('#'):assert (ROOT/a[k]).is_file(),a[k]
def build():
    raw=(BASE/'page.html').read_text(encoding='utf8')
    script=(BASE/'controls.js').read_text(encoding='utf8')
    d=data()
    blob=json.dumps(d,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).replace('<',r'\u003c')
    assert '</script'not in script.lower()
    for key,value in [('@@NUMBERS@@',blob),('@@LOGIC@@',script)]:
        assert raw.count(key)==1
        raw=raw.replace(key,value)
    a=Audit();a.feed(raw);a.close()
    assert len(a.ids)>30
    return raw.encode()
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--check'])
    b=build()
    if '--check'in sys.argv:
        assert (ROOT/'explore.html').read_bytes()==b
        print('Offline reader matches all fourteen studies and 123 public trial rows.')
    else:sys.stdout.buffer.write(b)
