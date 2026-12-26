"""Run the fixed mutation grammar on originals and failed rewrite candidates."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

from experiment import run, rows, save

CHILD = Path(__file__).resolve().with_name('neighborhood.py')


def search(task, code, is_source=False):
    start = perf_counter_ns()
    child = subprocess.run([sys.executable,'-I','-B',str(CHILD)],
        input=json.dumps([task, code, is_source]).encode(),capture_output=True,timeout=60,env={})
    if child.returncode:
        raise RuntimeError((task['id'],child.returncode,child.stderr.decode()[-600:]))
    text, log=json.loads(child.stdout)
    log['wall_ms']=round((perf_counter_ns()-start)*1e-6,3)
    return text,log


def choose(root, pool):
    starts=rows(root/'tasks.jsonl')
    originals=rows(root/'chosen.jsonl')
    def one(args):
        task,r=args
        assert task['id']==r['id']
        a,b=search(task,task['source'],is_source=True)
        if r['meta']['rewrite']['green']:
            p,q = None,dict(n=0,sha=None,ms=0,labels=[])
        else:
            p,q=search(task,r['picks']['rewrite'])
        return dict(id=r['id'],picks=dict(source=a,rewrite=p),meta=dict(source=b,rewrite=q))
    save(root/'neighbors.jsonl',list(pool.map(one,zip(starts,originals,strict=True))))


def score(root,pool):
    labels={r['id']:r for r in rows(root/'labels.jsonl')}
    def one(r):
        picks=r.pop('picks')
        for k,v in picks.items():
            assert (sha256(v.encode()).hexdigest() if v else None)==r['meta'][k]['sha']
        outcomes=run('audit',labels[r['id']],picks)['outcomes']
        for k,o in outcomes.items():
            r['meta'][k].update(o)
        return r
    cases=list(pool.map(one,rows(root/'neighbors.jsonl')))
    save(root/'effects.jsonl',cases)
    base=rows(root/'ledger.jsonl')
    for method in ('source','rewrite'):
        c=Counter()
        for r,b in zip(cases,base,strict=True):
            assert r['id']==b['id']
            pre=b['meta']['rewrite']
            m=r['meta'][method]
            good=bool(m['sha'] and m['blind'] and m['pack'])
            c['green']+=bool(m['sha'])
            c['correct']+=good
            c['extra']+=(not pre['green'] and good)
            c['extra_wrong']+=(not pre['green'] and m['sha'] and not good) or 0
            c['ms']+=round(m['ms'])
        print(method,c)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('op',choices=['choose','score'])
    ap.add_argument('root',type=Path)
    ap.add_argument('--workers',type=int,default=3)
    args=ap.parse_args()
    with ThreadPoolExecutor(args.workers) as pool:
        (choose if args.op=='choose' else score)(args.root,pool)
