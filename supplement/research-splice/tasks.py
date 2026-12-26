"""Build small reproducible Python repair tasks without inspecting the developer fix."""
import argparse
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from experiment import run, save

# Restrict the study to innocuous programming exercises, and to tasks that
# admit a single answer under the plain whitespace-insensitive checker.
OMIT = re.compile(r'\b(crypt\w*|cypher\w*|cipher\w*|decrypt\w*|encrypt\w*|break.?in|'
                  r'digest\w*|exploit\w*|hash\w*|hacking|malware|rsa|sha\d*|hack\w*|'
                  r'password\w*|phish\w*|private key|elliptic curve|public key|'
                  r'factoriz\w*|factoris\w*|factor.*primes?|discrete log\w*|'
                  r'authentication|attack\w*|bomb\w*|virus\w*|weapon\w*)\b',re.I)
RELAXED = re.compile(r'(?:relative or absolute|absolute or relative|relative error|absolute error|'
                     r'you may (?:output|print) any|multiple (?:valid |possible )?answers|any one of them|'
                     r'several (?:solutions|possible outputs)|any of (?:the |them)|different outputs are)',re.I)
KEY = 'rbr-placement-20261225'


def order(s):
    return sha256((KEY+':'+str(s)).encode()).digest()


def clean(text):
    # Drop trailing sample sections. They are often merged with a line number.
    text = re.split(r'(?im)^\s*(?:sample\s*(?:input|output)|input\s*example|examples?\s*$)',text)[0]
    text = re.sub(r'\n\n+', '\n', text)
    text = re.sub(r'(Problem Statement|Input|Output|Constraints)(?=[A-Z])',r'\1\n',text)
    return text.strip()


def cases(db, pid):
    rows = db.execute('SELECT id, input, output, origin FROM tests WHERE active AND problem_id=? ORDER BY id',(pid,))
    data = {}
    for ident,x,y,origin in rows:
        if not x or not y or not x.strip() or not y.strip() or len(x)+len(y)>2048:
            continue
        key = tuple(x.split())
        if key in data:
            if data[key][2].split() != y.split():
                return [],[]
            continue
        data[key] = (ident,x,y,origin)
    # Prefer two short samples from the publisher, then draw from the remainder.
    small = sorted((r for r in data.values() if len(r[1])+len(r[2]) <= 320),key=lambda r:order(r[0]))
    shown = [r for r in small if r[3] in (1,4)][:2]
    shown += [r for r in small if r not in shown][:4-len(shown)]
    held = [r for r in data.values() if r not in shown]
    return [(r[1],r[2]) for r in shown],[(r[1],r[2]) for r in held]


def prepare(db, split, count, cap, workers):
    test = {p for p, in db.execute('SELECT DISTINCT problem_id FROM bugs WHERE active AND language=5 AND split=2')}
    pools = defaultdict(list)
    for ident,pid,code in db.execute('SELECT id,problem_id,buggy_code FROM bugs WHERE active AND language=5 AND split=?',
                                     (split,)):
        if split!=2 and pid in test:
            raise ValueError('Problem overlap')
        pools[pid].append((ident,code))
    attempts = Counter()
    seen = set()
    packets = []
    labels = []
    def process(pid):
        conn = sqlite3.connect('file:'+str(db_file.resolve())+'?mode=ro',uri=True)
        try:
            record = conn.execute('SELECT text FROM problems WHERE problem_id=?',(pid,)).fetchone()
            if not record or not record[0]:
                return ('missing statement',[])
            text, = record
            if OMIT.search(text) or RELAXED.search(text):
                return ('scope',[])
            goal = clean(text)
            if not 50 <= len(goal)<=3200 or (len(re.findall(r'[a-zA-Z]',goal)) < .38*len(goal)):
                return ('statement',[])
            shown,held = cases(conn,pid)
            if len(shown)!=4 or len(held)<8:
                return ('tests',[])
            records = []
            unique = set()
            for ident,code in sorted(pools[pid],key=lambda x:order(x[0]))[:48]:
                if not (2 <= len(code.splitlines()) <= 50 and len(code)<=1500):
                    continue
                if OMIT.search(code) or '<|' in code or '__' in code.replace('__name__','').replace('__main__',''):
                    continue
                if code.strip() in unique:
                    continue
                unique.add(code.strip())
                task = dict(id=ident,group=pid,source=code,examples=shown,goal=goal)
                if run('eligible',task)['eligible']:
                    records.append((task,dict(id=ident,tests=held)))
                if len(records)>=cap:
                    break
            return ('accepted' if records else 'no example failure',records)
        finally:
            conn.close()

    pids=sorted(pools,key=order)
    with ThreadPoolExecutor(workers) as pool:
        # A bounded group avoids constructing the complete development population.
        for begin in range(0,len(pids),16):
            for reason,rows in pool.map(process,pids[begin:begin+16]):
                attempts[reason]+=1
                for task,lab in rows:
                    key=task['source'].strip()
                    if key in seen:
                        continue
                    seen.add(key)
                    packets.append(task)
                    labels.append(lab)
                if count and len(packets)>=count:
                    print('Development prefix',attempts)
                    return packets[:count],labels[:count]
            print(min(begin+16,len(pids)),'problems inspected,',len(packets),'starts',flush=True)
    print('Problems',attempts)
    return packets,labels


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--test',action='store_true')
    parser.add_argument('--cap',type=int,default=3)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    db_file=args.database
    root=args.out
    root.mkdir(exist_ok=True)
    db=sqlite3.connect('file:'+str(db_file.resolve())+'?mode=ro',uri=True)
    tasks,truth=prepare(db,2 if args.test else 0,None if args.test else 48,
                        args.cap if args.test else 1, args.workers)
    print(len(tasks),'tasks,',len({t['group'] for t in tasks}),'problems,',sum(len(t['tests']) for t in truth),'hidden checks')
    save(root/'tasks.jsonl',tasks)
    save(root/'labels.jsonl',truth)
