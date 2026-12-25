# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken==0.14.0"]
# ///
"""Isolate the value of repeating evidence rather than merely buying more.

Download only the pinned public material. Keep sources / tasks / model inputs
in an explicitly supplied private cache, outside the distribution.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import io
import json
from math import log
from pathlib import Path
import re
from statistics import mean
import tarfile
from urllib.request import urlopen

import tiktoken

HERE = Path(__file__).resolve().parent
PIN = 'f594a22b55ef5303ab68ff19399a573d2345dda7'
BASE = f'https://raw.githubusercontent.com/ScalingIntelligence/proactive-compute/{PIN}/proactive/benchmarks/'
REF = re.compile(r'(?<![\w.-])((?:[\w.-]+/)*[\w.-]+\.py)\b[`\'"]?(?:\s*[:,#(]\s*(?:lines?|L)?\s*(\d+))?',re.I)
ENC = tiktoken.get_encoding('o200k_base')


def tokens(s):
    return len(ENC.encode_ordinary(s))


def terms(s):
    raw = re.findall('[A-Za-z_][a-zA-Z_0-9]*',s)
    split = re.sub('([a-z0-9])([A-Z])',r'\1 \2',s).replace('_',' ')
    return [v.lower() for v in raw+re.findall('[A-Za-z]+',split) if len(v)>2]


def load(cache):
    cache.mkdir(parents=True,exist_ok=True)
    def fetch(url,key):
        f = cache/key
        if not f.exists():
            with urlopen(url,timeout=100) as response:
                data = response.read()
            f.write_bytes(data)
        return f.read_bytes()
    sets = fetch(BASE+'corpora.tsv',PIN+'-repos').decode().splitlines()
    questions = [json.loads(s) for s in fetch(BASE+'sweqa_pro/v1/questions.jsonl',PIN+'-questions').splitlines()]
    def repo(info):
        _,name,url,rev = info.split('\t')
        slug = url.removeprefix('https://github.com/').removesuffix('.git')
        data = fetch(f'https://codeload.github.com/{slug}/tar.gz/{rev}',rev+'.tar.gz')
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as arc:
            src = {m.name.split('/',1)[1]:arc.extractfile(m).read().decode(errors='ignore').splitlines()
                   for m in arc if m.isfile() and m.name.endswith('.py')}
        return name,(rev,src)
    with ThreadPoolExecutor(5) as pool:
        repos = dict(pool.map(repo,[s for s in sets if s.startswith('sweqa_pro\t')]))
    assert len(repos)==14 and len(questions)==140
    return repos,questions


def references(src,gold):
    out = set()
    for ref,num in REF.findall(gold):
        if not num:
            continue
        paths = [ref] if ref in src else [p for p in src if p.endswith('/'+ref)]
        if len(paths)==1 and 1<=int(num)<=len(src[paths[0]]):
            out.add((paths[0],int(num)))
    return out


class Index:
    def __init__(self,src):
        self.src = src
        self.df = Counter()
        self.blocks = []
        for p,lines in src.items():
            for i in range(0,len(lines),40):
                j = min(i+48,len(lines))
                z = Counter(terms(p+'\n'+'\n'.join(lines[i:j])))
                self.blocks.append(((p,i,j),z,z.total()))
                self.df.update(z.keys())
                if j==len(lines):
                    break
        self.avg = mean(b[2] for b in self.blocks)
        self.weights = {}

    def render(self,b):
        p,i,j = b
        return f'\n--- {p} : {i+1}-{j} ---\n' + '\n'.join(self.src[p][i:j])+'\n'

    def cost(self,b):
        if b not in self.weights:
            self.weights[b] = tokens(self.render(b))
        return self.weights[b]

    def rank(self,query):
        weights = {w:log((len(self.blocks)+1)/(self.df[w]+.5)) for w in sorted(set(terms(query)))}
        def score(x):
            _,tf,n = x
            k = 1.2*(.25+.75*n/self.avg)
            return sum(idf*2.2*tf[w]/(k+tf[w]) for w,idf in weights.items() if w in tf)
        return [b[0] for b in sorted(self.blocks,key=score,reverse=True)]

    def units(self,ranked,method,cap):
        if method=='chunks':
            return ranked
        eligible = {p:(p,0,len(self.src[p])) for p,i,j in ranked}
        if method=='files':
            return list(eligible.values())
        # For small files promote the best hit to its whole source file.
        # Otherwise retain its individual passages. No learned selector.
        assert method=='mixed'
        return list(dict.fromkeys(eligible[b[0]] if self.cost(eligible[b[0]])<=cap//4 else b
                                  for b in ranked))

    def pack(self,units,limit):
        picked = []
        for b in units:
            n = self.cost(b)
            if n<=limit:
                picked.append(b)
                limit -= n
        return picked

    def views(self,units,cap,share):
        first = self.pack(units,cap)
        used_by_first = set(first)
        rest = [b for b in units if b not in used_by_first]
        # A prefix of the original order, stopping at the first block that
        # would cross the target. Identical first view at every overlap rate.
        used = 0
        prefix = []
        for b in first:
            if used+self.cost(b)>cap*share:
                break
            used += self.cost(b)
            prefix.append(b)
        extra = self.pack(rest,cap-used)
        assert not set(extra)&set(first)
        return first,prefix,extra


def hit(refs,units):
    return {(p,n) for p,n in refs if any(p==q and i<n<=j for q,i,j in units)}


def measure(index,refs,units,cap,share):
    one,copy,extra = index.views(units,cap,share)
    a = hit(refs,one)
    b = hit(refs,extra)
    c = hit(refs,copy)|b
    reach = a==refs or c==refs
    necessary = reach and a!=refs and b!=refs
    # Repeated chunks can straddle repeated source lines: a prefix has
    # marginal value only if removing the whole prefix actually hurts.
    assert not necessary or bool(refs-b)
    length = lambda v:sum(index.cost(x) for x in v)
    return dict(first=int(a==refs),pair=int(reach),co_located=int(necessary),
                joint=int(a|b==refs),all_hits=len(a|b),alone_new=int(a!=refs and b==refs),
                unique_tokens=length(one)+length(extra),repeated_tokens=length(copy) if extra else 0,
                calls=1+int(bool(extra)))


def summarize(rows):
    out = {}
    for key in sorted(rows[0]['arms']):
        arm = [row['arms'][key] for row in rows]
        t = {k:sum(item[k] for item in arm) for k in arm[0]}
        base = key.rsplit('-',1)[0]+'-0'
        assert t['first']+t['alone_new']+t['co_located']==t['pair']<=t['joint']
        t['gain_vs_zero'] = sum(m['pair']>r['arms'][base]['pair'] for m,r in zip(arm,rows))
        t['loss_vs_zero'] = sum(m['pair']<r['arms'][base]['pair'] for m,r in zip(arm,rows))
        out[key] = t
    return out


def run(cache):
    repos,questions = load(cache)
    rows = []
    for name,(rev,src) in repos.items():
        idx = Index(src)
        for i,q in enumerate(questions):
            if q['ctx_id']!=name:
                continue
            assert q['meta']['commit_id']==rev
            refs = references(src,q['gold'])
            if not refs:
                continue
            rank = idx.rank(q['question'])
            arms = {}
            for k in [4,8,16,32,64]:
                for m in ['chunks','files','mixed']:
                    units = idx.units(rank,m,k*1024)
                    for share in [0,12.5,25,50,75]:
                        key = f'{m}-{k}-{share}'
                        arms[key] = measure(idx,refs,units,k*1024,share/100)
            rows.append(dict(index=i,repo=name,n=len(refs),arms=arms))
    assert (len(rows),sum(row['n'] for row in rows))==(110,561)
    totals = summarize(rows)
    for m in ['chunks','files','mixed']:
        for k in [4,8,16,32,64]:
            print(m,k,totals[f'{m}-{k}-0']['first'],[(t['pair'],t['co_located'],t['joint']) for s in [0,12.5,25,50,75] for t in [totals[f'{m}-{k}-{s}']]])
    (HERE/'outcomes.json').write_text(json.dumps(rows,separators=(',',':'))+'\n')
    (HERE/'summary.json').write_text(json.dumps(totals,indent=2)+'\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path)
    run(parser.parse_args().cache)
