# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken==0.14.0"]
# ///
"""Reconstruct the public proactive-compute measurements and price scenarios.

Read compressed source archives in memory. No extracted repository code runs.
No model calls, no source or question text in the results.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
from math import log
from pathlib import Path
import re
from statistics import mean
import tarfile
from urllib.request import urlopen

import tiktoken

HERE = Path(__file__).parent
REV = 'f594a22b55ef5303ab68ff19399a573d2345dda7'
BASE = 'https://raw.githubusercontent.com/ScalingIntelligence/proactive-compute/'+REV+'/'
ENC = tiktoken.get_encoding('o200k_base')
EXCLUDE = re.compile(r'(^|/)(docs?/|tests?(/|_)|conftest\.py|examples?/|[^/]+_test\.py)')
REF = re.compile(r'(?<![\w.-])((?:[\w.-]+/)*[\w.-]+\.py)\b[`\'"]?(?:\s*[:,#(]\s*(?:lines?|L)?\s*(\d+))?',re.I)


def nt(s):
    return len(ENC.encode_ordinary(s))


def get(path):
    return urlopen(BASE+path,timeout=70).read().decode()


def terms(s):
    raw = re.findall('[A-Za-z_][a-zA-Z_0-9]*',s)
    parts = re.sub('([a-z0-9])([A-Z])',r'\1 \2',s).replace('_',' ')
    return [v.lower() for v in raw+re.findall('[A-Za-z]+',parts) if len(v)>2]


def repository(pair):
    row, questions = pair
    _,name,repo,rev = row.split('\t')
    slug = repo.removeprefix('https://github.com/').removesuffix('.git')
    url = f'https://codeload.github.com/{slug}/tar.gz/{rev}'
    src = {}
    with urlopen(url,timeout=90) as buf, tarfile.open(fileobj=buf,mode='r|gz') as archive:
        for m in archive:
            if m.isfile() and m.name.endswith('.py'):
                src[m.name.split('/',1)[1]] = archive.extractfile(m).read().decode(errors='ignore')
    sizes = {k:nt(v) for k,v in src.items()}
    lines = {k:len(v.splitlines()) for k,v in src.items()}
    core = {k for k in src if not EXCLUDE.search(k)}
    blocks = []
    df = Counter()
    for path,txt in src.items():
        v = txt.splitlines()
        for a in range(0,len(v),40):
            b = min(a+48,len(v))
            text = path+'\n'+'\n'.join(v[a:b])
            tf = Counter(terms(text))
            blocks.append((path,a+1,b,nt(text)+8,tf,tf.total()))
            df.update(tf.keys())
            if b==len(v):
                break
    avg = mean(z[-1] for z in blocks)
    cov = Counter()
    # Fixed geometry (three whole-file groups) across unlike repo sizes.
    # Include all Python, even tests. Select windows by the question alone.
    buckets = [[],[],[]]
    for p in sorted(sizes,key=lambda k:(-sizes[k],k)):
        min(buckets,key=lambda g:sum(sizes[k] for k in g)).append(p)
    position = {p:i for i,b in enumerate(buckets) for p in b}
    total_size = sum(sizes.values())
    cap = total_size - min(sum(sizes[p] for p in b) for b in buckets)
    geometry = Counter()
    for q in questions:
        if q['ctx_id']!=name:
            continue
        assert q['meta']['commit_id']==rev
        query = set(terms(q['question']))
        weights = {w:log((len(blocks)+1)/(df[w]+.5)) for w in sorted(query)}
        def bm25(z):
            c = 1.2*(.25+.75*z[-1]/avg)
            return sum(idf*2.2*z[-2][w]/(c+z[-2][w]) for w,idf in weights.items() if w in z[-2])
        ranked = sorted(blocks,key=bm25,reverse=True)
        masses = Counter()
        for b in ranked[:8]:
            masses[position[b[0]]] += bm25(b)
        picks = sorted(range(3),key=lambda i:-masses[i])
        # Grade only explicit, uniquely located path + line references.
        cited = set()
        for ref, num in REF.findall(q['gold']):
            if not num:
                continue
            match = [ref] if ref in src else [p for p in src if p.endswith('/'+ref)]
            if len(match)==1 and 1<=int(num)<=lines[match[0]]:
                cited.add((match[0],int(num)))
        cov['questions'] += 1
        cov['with_citations'] += bool(cited)
        cov['cited'] += len(cited)
        cov['core'] += sum(p in core for p,n in cited)
        if cited:
            groups = {position[p] for p,n in cited}
            # Compare the triangle with a whole-file retriever allowed the
            # exact same maximum tokens per window. Rank a file by its best
            # scoring chunk. First fill the primary window, then pack every
            # omitted file and use remaining space for the top-ranked files.
            order = list(dict.fromkeys(v[0] for v in ranked))
            empty = src.keys()-set(order)
            assert not any(sizes[p] for p in empty)
            order.extend(sorted(empty))
            def pack(start, limit=cap):
                chosen = set(start)
                left = limit-sum(sizes[p] for p in chosen)
                assert left>=0
                for path in order:
                    if path not in chosen and sizes[path]<=left:
                        chosen.add(path)
                        left -= sizes[path]
                return chosen
            first = pack([])
            only = sizes.keys()-first
            second = pack(only)
            assert first|second == sizes.keys()
            paths = {p for p,n in cited}
            # A and B denote the first and second windows. A△B contains all
            # the missing pairs: one file exclusive to each window.
            # If it is too large, fall back to the original
            # balanced three-way partition for the guaranteed variant.
            rest = first^second
            third_size = sum(sizes[p] for p in rest)
            third_fits = third_size<=cap
            both = paths<=first or paths<=second
            # Sensitivity: allow 1% slack on the third only vs. a hard
            # ceiling on all three; also try a non-guaranteed third view.
            geometry['slack_fit'] += third_size<=cap*1.01
            geometry['slack_hits'] += (both or paths<=rest) if third_size<=cap*1.01 else len(groups)<=2
            clipped = set()
            left = cap
            for p in order:
                if p in rest and sizes[p]<=left:
                    left -= sizes[p]
                    clipped.add(p)
            geometry['three_ranked'] += both or paths<=pack(clipped)
            geometry['can_close'] += third_fits
            if third_fits:
                third = pack(rest)
                assert all((a in first and b in first) or (a in second and b in second)
                           or (a in third and b in third) for a in src for b in src)
                geometry['closed'] += both or paths<=third
                geometry['tier_closed'] += sum(sizes[p] for t in (first,second,third) for p in t)
                geometry['last_gain'] += not both and paths<=third
            else:
                geometry['closed'] += len(groups)<=2
                geometry['tier_closed'] += 2*total_size
            geometry['common'] += sum(sizes[p] for p in first&second)
            geometry['all_core'] += paths<=core
            for limit in (4096,16384,32768,65536):
                raw = pack([],limit)
                geometry[f'whole_{limit}'] += paths<=raw
                geometry[f'whole_cost_{limit}'] += sum(sizes[p] for p in raw)
            geometry['ranked_one'] += paths<=first
            geometry['ranked_split'] += paths<=first or paths<=only
            geometry['ranked_overlap'] += both
            geometry['ranked_vs_triangle'] += (paths<=first) and len(groups)>2
            geometry['triangle_vs_ranked'] += not paths<=first and len(groups)<=2
            geometry['tier1'] += sum(sizes[p] for p in first)
            geometry['tier2'] += sum(sizes[p] for p in second)
            geometry['tier3'] += 2*total_size
            geometry['usable'] += 1
            geometry['one'] += groups <= set(picks[:2])
            geometry['disjoint'] += groups <= set(picks[:2]) or groups == {picks[2]}
            geometry['overlap'] += not {picks[1],picks[2]} <= groups
            geometry['triangle'] += len(groups)<=2
            geometry['only_one_group'] += len(groups)==1
            geometry['multi_file'] += len({p for p,n in cited})>1
        for budget in (4096,16384,32768,cap):
            total = 0
            hits = set()
            for path,start,end,toks,_,_ in ranked:
                if total+toks>budget:
                    continue
                total += toks
                hits.update((p,n) for p,n in cited if p==path and start<=n<=end)
            key = 'matched' if budget==cap else str(budget)
            cov[key] += len(hits)
            cov[f'{key}_cost'] += total
            if cited:
                geometry[f'complete_{key}'] += hits==cited
    return dict(name=name,repo=slug,rev=rev,all_py=sum(sizes.values()),
                core=sum(sizes[p] for p in core),coverage=dict(cov),geometry=dict(geometry),
                buckets=[sum(sizes[p] for p in g) for g in buckets])


def sample(d):
    items = d.get('items',d.get('think_items',[]))
    tool = [i.get('type')=='function_call_output' for i in items]
    return dict(outputs=sum(tool),groups=sum(t and not tool[i-1] for i,t in enumerate(tool)),
                tool_tok=sum(nt(i['output']) for i,t in zip(items,tool) if t),
                first=nt(items[0]['content']), answer=nt(d.get('pred','')))


def average(rows, key):
    return mean(float(r[key]) for r in rows)


def main():
    files = ['proactive/benchmarks/corpora.tsv','proactive/benchmarks/sweqa_pro/v1/questions.jsonl',
             'results/analysis/uncapped_test_cells.csv','results/analysis/compression_cells.csv',
             'results/offline/luna_seed_means.csv','results/offline/deepseek_cost_per_question.csv',
             'offline/rollouts/sweqa_pro/study_P16384.json',
             'offline/rollouts/sweqa_pro/test_P0_T1024.json',
             'offline/rollouts/sweqa_pro/test_P16384_T1024.json']
    with ThreadPoolExecutor(5) as pool:
        data = list(pool.map(get,files))
        tasks = [json.loads(s) for s in data[1].splitlines() if s]
        rows = [r for r in data[0].splitlines() if r.startswith('sweqa_pro\t')]
        repos = list(pool.map(repository,[(r,tasks) for r in rows]))
    uncapped, compressed, luna, deep = [
        [r for r in csv.DictReader(io.StringIO(v)) if r['bed']=='sweqa_pro']
        for v in data[2:6]]
    samples = [sample(json.loads(v)) for v in data[6:]]
    print('published examples',samples)
    assert len(tasks)==140 and len(repos)==14
    assert len(uncapped)==720 and len(luna)==135
    keys = {r['ctx_id'] for r in uncapped}
    assert keys=={r['name'] for r in repos[:5]}
    coverage = sum((Counter(r['coverage']) for r in repos),Counter())
    geometry = sum((Counter(r['geometry']) for r in repos),Counter())
    print('coverage',coverage)
    print('geometry',geometry)
    def key(r):
        return r['ctx_id'],r['q_id'],r['seed'],r['arm']
    lengths = {}
    grades = defaultdict(list)
    for r in compressed:
        if r['run']=='deepseek_sweqa_pro':
            k = key(r)
            assert lengths.setdefault(k,int(r['artifact_tok']))==int(r['artifact_tok'])
        grades[r['run']+':'+r['arm']+':'+r['T']].append(r)
    summaries = {k:[average(v,'score'),average(v,'artifact_tok')] for k,v in grades.items()}
    groups = defaultdict(list)
    for r in uncapped:
        if r['arm']=='d64':  # no corresponding lengths in compression_cells.csv
            continue
        groups[r['arm']].append(r | {'artifact':lengths[key(r)]})
    assert all(len(v)==90 for v in groups.values())
    assert len(set(key(r)[:3] for r in uncapped))==90
    means = {k:[average(v,c) for c in ('score','think_tok','tool_calls','artifact')]
             for k,v in groups.items()}
    totals = {}
    for p,t in sorted({(int(r['P']),int(r['T'])) for r in luna}):
        subset = [r for r in luna if int(r['P'])==p and int(r['T'])==t]
        totals[f'{p}:{t}'] = [average(subset,'acc'),average(subset,'tool_calls')]
    comparisons = {}
    for k,v in groups.items():
        base = {key(r)[:3]:float(r['score']) for r in groups['none']}
        deltas = {p:mean(float(r['score'])-base[key(r)[:3]] for r in v if r['ctx_id']==p)
                  for p in sorted(keys)}
        comparisons[k] = dict(mean=means[k],delta_by_repo=deltas)
    print('uncapped',means)
    output = dict(commit=REV,examples=samples,repos=repos,coverage=dict(coverage),geometry=dict(geometry),
                  uncapped=comparisons,compression=summaries,luna=totals,
                  deepseek={r['P']+':'+r['T']:[float(r['accuracy']),float(r['generated_tok_per_question'])]
                            for r in deep})
    (HERE/'study.json').write_text(json.dumps(output,indent=2)+'\n')
    # Store public measurements without any source, answer or task text.
    numeric = {k:[[r['ctx_id'],float(r['think_tok']),int(r['tool_calls']),r['artifact']] for r in v]
               for k,v in groups.items()}
    (HERE/'cells.json').write_text(json.dumps(numeric,separators=(',',':'))+'\n')


if __name__ == '__main__':
    main()
