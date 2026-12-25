"""Measure complementarity and depth on paired GPT-6.1 Sol ProgramBench runs.

Inputs (under the supplied directory): subagent_study_v56_supplement/scores/
and three ProgramBench test manifests, named delta.json, lcss.json, solar.json.
Only data files are read. No agent code is executed. See README.md for sources.
"""
from collections import Counter
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
TASKS = {'delta': 'Delta', 'lcss': 'Lightning CSS', 'solar': 'Solar'}


def read(path):
    return json.loads(path.read_text())


def manifest(root, task):
    # The public Delta manifest has a trailing comma in a reason object.
    text = (root / f'{task}.json').read_text()
    data = json.loads(re.sub(r',\s*([}\]])', r'\1', text))
    active = set()
    for branch, spec in data['branches'].items():
        if not spec['ignored']:
            ignored = {k['name'] for k in spec['ignored_tests']}
            active.update((branch, k.removeprefix('eval.')) for k in spec['tests'] if k not in ignored)
    return active


def score(folder, checkpoint, keys):
    base = folder / 'evaluations_direct'
    observed = read(base / checkpoint / 'result.json')
    assert not observed['error_code']
    rec = observed
    while prior := rec.get('dedup_of'):
        checkpoint = prior
        rec = read(base / prior / 'result.json')
    outcomes = read(base / checkpoint / 'verifier' / 'programbench_eval.json')
    results = {}
    for row in outcomes['test_results']:
        key = row['branch'], row['name'].removeprefix('eval.')
        if key in keys:
            results[key] = results.get(key, True) and row['status'] == 'passed'
    passed = {k for k, ok in results.items() if ok}
    assert len(passed) == observed['n_passed'], (folder, checkpoint, len(passed), observed['n_passed'])
    return passed, observed['n_tests']


def at(folder, slot, keys, step=1):
    checkpoint, = (folder / 'evaluations_direct').glob(f's{step:02}-t*-{slot:04}')
    return score(folder, checkpoint.name, keys)[0]


def final(folder, keys):
    for ck in ('s01-final', 's01-deadline', 's01-final-workspace'):
        if (folder / 'evaluations_direct' / ck / 'result.json').exists():
            return score(folder, ck, keys)[0]
    raise ValueError(folder)


def usage(folder):
    thread, = read(folder / 'threads.json')['threads']
    v = thread['tokens']
    assert v['total_tokens'] == v['input_tokens'] + v['output_tokens']
    return Counter(minutes=thread['minutes'], output=v['output_tokens'],
                   cached=v['cached_input_tokens'], fresh=v['input_tokens'] - v['cached_input_tokens'])


def price(row):
    return (.10*row['cached'] + 2.50*row['fresh'] + 10*row['output'])/1e6


def group(key):
    # Approximate test families by Python module / class, ignoring parameters.
    return key[1].split('[', 1)[0].rsplit('.', 1)[0]


def by_family(*versions):
    counts = [Counter(map(group, v)) for v in versions]
    return sum(max(c[k] for c in counts) for k in set().union(*counts))


def compare(seed, a, b, deep, narrow=None, wide_usage=None, deep_usage=None):
    pa, pb = a-seed, b-seed
    row = dict(a=len(a), b=len(b), newA=len(pa), newB=len(pb),
               lostA=len(seed-a), lostB=len(seed-b), both=len(pa & pb),
               union=len(a | b), seedUnion=len(a | b | seed),
               family=by_family(a, b), seedFamily=by_family(a, b, seed),
               deep=list(map(len, deep)), majority=len((a & b) | (seed & (a | b))))
    if narrow is not None:
        row['continued'] = len(narrow)
        row['onlyContinued'] = len(narrow - seed - a - b)
    if wide_usage:
        row.update(wideUsage=dict(wide_usage), deepUsage=list(map(dict, deep_usage)),
                   wideUSD=price(wide_usage), deepUSD=list(map(price, deep_usage)))
    return row


def measure(root, task):
    keys = manifest(root, task)
    base = root / 'subagent_study_v56_supplement/scores/programbench-codex'

    def chain(i):
        folders = sorted(base.glob(f'branch-solo/gpt-6.1-sol/s2-{task}-{i}-s*-*/instances/*'))
        assert [read(d/'run.json')['segment'] for d in folders] == [1, 2, 3, 4]
        for parent, child in zip(folders, folders[1:]):
            prev_ck = read(child/'run.json')['prev_checkpoint']
            assert score(parent, prev_ck, keys)[0] == final(parent, keys)
        return folders

    chains = [chain(i) for i in (1, 2)]
    fa, fb = [c[0] for c in chains]
    meta, other = [read(d/'run.json') for d in (fa, fb)]
    for k in ('source_cell', 'source_checkpoint', 'prev_tree', 'source_score'):
        assert meta[k] == other[k]
    source = base / meta['source_cell']
    seed, n = score(source, meta['source_checkpoint'], keys)
    assert len(seed) == meta['source_score']
    # Original Lightning CSS run has a 6.8-hour gap; use the published
    # uninterrupted, same-checkpoint resume for the hour comparison.
    if task == 'lcss':
        cont, = base.glob('branch-same/gpt-6.1-sol/s1g61-lcss-r2-*/instances/*')
        assert score(cont, meta['source_checkpoint'], keys)[0] == seed
        resumed = at(cont, 6, keys, 2)
    else:
        resumed = at(source, 55, keys)
    a, b = [at(d, 6, keys) for d in (fa, fb)]
    hours = {1: compare(seed, a, b, [at(d, 12, keys) for d in (fa, fb)], resumed)}
    examples = [Counter(map(group, v)).most_common(4) for v in (a-b-seed, b-a-seed)]
    # For each test fixed on only one branch at 1h, does its peer pass
    # at these later endpoints? This need not be monotone.
    first_only, second_only = a-seed-b, b-seed-a
    late = {}
    for j in range(4):
        xa, xb = [final(c[j], keys) for c in chains]
        late[3*(j+1)] = dict(stillMissing=len(first_only-xb) + len(second_only-xa),
                             retained=len(first_only & xa) + len(second_only & xb))
    for segments in (1, 2):
        wide = [final(c[segments-1], keys) for c in chains]
        deep = [final(c[2*segments-1], keys) for c in chains]
        def total(n):
            return [sum((usage(d) for d in c[:n]), Counter()) for c in chains]
        hours[3*segments] = compare(seed, *wide, deep, wide_usage=sum(total(segments), Counter()),
                                    deep_usage=total(2*segments))
    return dict(name=TASKS[task], seed=len(seed), tests=n, hours=hours, examples=examples, later=late)


if __name__ == '__main__':
    groups = [measure(Path(sys.argv[1]), t) for t in TASKS]
    (HERE / 'branches.json').write_text(json.dumps(groups, indent=2)+'\n')
    for task in groups:
        print(task['name'], task['seed'], '/', task['tests'])
        for h, row in task['hours'].items():
            print(h, {k:v for k, v in row.items() if 'Usage' not in k})
