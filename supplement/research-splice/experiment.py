"""Dispatch one sealed interpreter per problem, with grading in a second pass."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

CHILD = Path(__file__).resolve().with_name('judge.py')


def run(op, *args):
    if sys.platform!='darwin' or sys.version_info[:2]!=(3,13):
        raise RuntimeError('This harness needs macOS and Python 3.13')
    start = perf_counter_ns()
    child = subprocess.run([sys.executable,'-I','-B',str(CHILD),op],
                           input=json.dumps(args).encode(),capture_output=True,timeout=90,env={})
    if child.returncode:
        msg = child.stderr.decode(errors='replace').splitlines()
        raise RuntimeError((op,args[0]['id'],child.returncode,msg[-4:]))
    out = json.loads(child.stdout)
    out['wall_ms'] = round((perf_counter_ns()-start)*1e-6,3)
    return out


def rows(path):
    return [json.loads(l) for l in path.read_bytes().splitlines()]


def save(path, data):
    with path.open('x') as f:
        for r in data:
            print(json.dumps(r,separators=(',',':')),file=f)


def decide(root, pool):
    tasks = rows(root/'tasks.jsonl')
    answers = defaultdict(dict)
    for r in rows(root/'answers.jsonl'):
        assert hashlib.sha256(r['text'].encode()).hexdigest()==r['answer_sha']
        assert r['method'] not in answers[r['id']]
        answers[r['id']][r['method']] = r
    assert len(tasks)==len(answers)
    assert all(set(a)=={'range','search','rewrite'} for a in answers.values())
    def select(task):
        calls=answers[task['id']]
        entry = run('select',task,{k:r['text'] for k,r in calls.items()})
        entry['calls'] = {k:{name:v for name,v in r.items() if name not in ('text','id','method')}
                          for k,r in calls.items()}
        return entry
    choices = list(pool.map(select,tasks))
    save(root/'chosen.jsonl',choices)
    print('Frozen choices:',hashlib.sha256((root/'chosen.jsonl').read_bytes()).hexdigest(),flush=True)


def score(root, pool):
    labels={r['id']:r for r in rows(root/'labels.jsonl')}
    choices=rows(root/'chosen.jsonl')
    assert len(labels)==len(choices)
    def audit(row):
        picks = row.pop('picks')
        for k,v in picks.items():
            assert (hashlib.sha256(v.encode()).hexdigest() if v is not None else None)==row['meta'][k]['sha']
        res = run('audit',labels[row['id']],picks)
        row['audit_ms'] = res.pop('wall_ms')
        outcomes = res.pop('outcomes')
        for k,v in outcomes.items():
            row['meta'][k].update(v)
        return {**row,**res}
    scored = list(pool.map(audit,choices))
    save(root/'ledger.jsonl',scored)
    print('Audited:',len(scored),'starts,',sum(r['blind_n'] for r in scored),'withheld inputs')
    for k in scored[0]['meta']:
        a=[r['meta'][k] for r in scored]
        print(k, sum(m['valid'] for m in a),sum(m['green'] for m in a),
              sum(m['green'] and m['blind'] and m['pack'] for m in a))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('op',choices=['decide','score'])
    ap.add_argument('root',type=Path)
    ap.add_argument('--workers',type=int,default=3)
    args=ap.parse_args()
    with ThreadPoolExecutor(args.workers) as pool:
        (decide if args.op=='decide' else score)(args.root,pool)
