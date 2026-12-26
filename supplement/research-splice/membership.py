"""Fixed problem IDs and digests. Reconstruct the enrolled tasks without timeout-dependent screening."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from experiment import rows,save
from tasks import cases,clean

HERE=Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def entry(root):
    t,l=root/'tasks.jsonl',root/'labels.jsonl'
    items=[]
    for x,y in zip(rows(t),rows(l),strict=True):
        assert x['id']==y['id']
        items.append([x['id'],x.get('group',x['id']),len(x['source'].splitlines()),len(x['source'])])
        if 'entry' not in x:
            inputs={tuple(s.split()) for s,_ in x['examples']}
            hidden={tuple(s.split()) for s,_ in y['tests']}
            assert len(inputs)==4 and len(hidden)==len(y['tests'])>=8 and not inputs & hidden
    assert len(items)==len({r[0] for r in items})
    return dict(tasks_sha=digest(t),labels_sha=digest(l),items=items)


def inventory(root):
    sets={s:entry(root/s) for s in ('dev','test','he')}
    assert not {r[1] for r in sets['dev']['items']}&{r[1] for r in sets['test']['items']}
    for attr in ('source','goal','id'):
        assert not ({r[attr] for r in rows(root/'dev/tasks.jsonl')}&{r[attr] for r in rows(root/'test/tasks.jsonl')})
    return sets


def replay(root, db_file):
    db=sqlite3.connect('file:'+str(db_file.resolve())+'?mode=ro',uri=True)
    for split,ident in [('dev',0),('test',2)]:
        expect=json.loads((HERE/'membership.json').read_bytes())[split]
        tasks,labels=[],[]
        for key,group,_,_ in expect['items']:
            src,pid=db.execute('SELECT buggy_code,problem_id FROM bugs WHERE problem_id=? AND id=? AND active AND language=5 AND split=?',(group,key,ident)).fetchone()
            assert group==pid
            text,=db.execute('SELECT text FROM problems WHERE problem_id=?',(pid,)).fetchone()
            inputs,held=cases(db,pid)
            tasks.append(dict(id=key,group=pid,source=src,examples=inputs,goal=clean(text)))
            labels.append(dict(id=key,tests=held))
        dest=root/split
        dest.mkdir(parents=True,exist_ok=True)
        save(dest/'tasks.jsonl',tasks)
        save(dest/'labels.jsonl',labels)
        assert entry(dest)==expect
        print(split,len(tasks),'reconstructed')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--rebuild',type=Path,metavar='DB')
    a=p.parse_args()
    if a.rebuild:
        replay(a.root,a.rebuild)
    else:
        print(json.dumps(inventory(a.root),separators=(',',':')))
