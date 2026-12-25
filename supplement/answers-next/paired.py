"""Hosted repair replay. Python 3.11+, stdlib. Reads public artifacts in memory.

No model calls, upstream code execution, checkout or extraction to disk.
Published test outcomes enter scoring only. Output contains aggregates only.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
from random import Random
import re
from statistics import median
import tarfile
from urllib.request import urlopen

REV = '1d2eba147b25d167110114b775c2c85e04eebf43'
SRC = f'buaabarty/beyond-localization/{REV}/'
ARCHIVE = 'archives/context_runs.tar.gz'
OID = 'fc8eaa8e9a1b62a9b68dbffacf7aa85154618665b260bc7668295ca014eaabc9'
ARMS = dict(bm25_top5='B', m5_unknown='S', m15_unknown='W',
            targets_first='F', targets_last='L')
HEADER = re.compile(r'^### (\S+)\nCandidate C(\d{4}) \(([^\n]+)\)\n', re.M)
N = 10000


def fetch(path):
    domain = ('media.githubusercontent.com/media/' if path == ARCHIVE
              else 'raw.githubusercontent.com/')
    with urlopen('https://' + domain + SRC + path, timeout=120) as response:
        data = response.read()
    if path == ARCHIVE:
        assert len(data) == 73986517 and sha256(data).hexdigest() == OID
        return data
    return list(csv.DictReader(io.StringIO(data.decode())))


def split_prompt(request):
    assert (request['model'], request['temperature'], request['top_p'],
            request['extra_body']['thinking']['type'], request['max_tokens'],
            request['n'], request['stream']) == ('deepseek-flash', 0, 1, 'disabled', 8192, 1, False)
    system, user = request['messages']
    assert (system['role'], user['role']) == ('system', 'user')
    before, inner = user['content'].split('--- BEGIN FILE ---\n```\n')
    code, after = inner.split('```\n--- END FILE ---')
    headers = list(HEADER.finditer(code))
    assert headers[0].start() == 0
    # The position ID changes between arms. Retain path, qualified name, source
    # (minus trailing separator newlines) and multiplicity, not just file names.
    blocks = []
    for i, h in enumerate(headers):
        assert int(h[2]) == i+1
        end = headers[i+1].start() if i+1 < len(headers) else len(code)
        body = code[h.end():end].rstrip('\n')
        blocks.append((h[1], h[3], sha256(body.encode()).digest()))
    return (system['content'], before, after), blocks


def read_archive(blob):
    raw = defaultdict(dict)
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r|gz') as tar:
        for m in tar:
            if not m.isfile():
                continue
            parts = m.name.split('/')
            if len(parts) != 5 or parts[2] != 'deepseek':
                continue
            _, experiment, _, group, file = parts
            if experiment not in ('ladder', 'order', 'pruning'):
                continue
            key, ext = file.rsplit('.', 1)
            task, arm = key.rsplit('__', 1)
            if arm not in ARMS:
                continue
            record = raw[task, ARMS[arm]]
            assert (group, ext) not in record
            record[group, ext] = tar.extractfile(m).read()
    return raw


def check_record(task, record, row):
    prompt, blocks = split_prompt(json.loads(record['requests', 'json']))
    reply = json.loads(record['responses', 'bin'])
    answer, = reply['choices']
    assert reply['model'] == 'deepseek-flash'
    assert str(datetime.fromtimestamp(reply['created'], timezone.utc).date()) == '2026-12-08'
    assert answer['message']['content'].encode() == record['responses', 'txt'] != b''
    assert row['finish_reason'] == answer['finish_reason']
    u = reply['usage']
    inp, hits, out = u['prompt_tokens'], u['prompt_cache_hit_tokens'], u['completion_tokens']
    assert inp == hits + u['prompt_cache_miss_tokens'] and inp + out == u['total_tokens']
    assert out == int(row['output_tokens'])
    patch = record['patches', 'diff']
    assert bool(patch) == (('reports', 'json') in record)
    wall, passed = 0, False
    if patch:
        r = json.loads(record['reports', 'json'])
        assert r['instance_id'] == task and r['patch_sha256'] == sha256(patch).hexdigest()
        assert r['process_exit'] == 0 and r['status'] == 'scored'
        wall = r['wall_seconds']
        tests = r['report'][task]['tests_status']
        fixes, preserves = tests['FAIL_TO_PASS'], tests['PASS_TO_PASS']
        passed = bool(fixes['success']) and not fixes['failure'] and not preserves['failure']
        assert passed == r['resolved'] == r['report'][task]['resolved']
    assert row['resolved'] == str(passed).lower()
    # Repricing scenarios, USD/M off-peak. No historical cache assumption in cold.
    return dict(prompt=prompt, blocks=blocks, inp=inp, hit=hits, out=out,
                patch=bool(patch), passed=passed, wall=wall, clipped=answer['finish_reason']=='length')


def load():
    tables = ['data/context/' + n + '_deepseek.csv' for n in ('prune', 'ladder', 'order')]
    with ThreadPoolExecutor(6) as pool:
        blob, tasks, functions, *rows = pool.map(fetch, [
            ARCHIVE, 'data/tasks.csv', 'data/target_functions.csv', *tables])
    counts = {r['instance_id']: int(r['target_function_count'])
              for r in tasks if r['target_function_count']}
    targets = defaultdict(list)
    for r in functions:
        targets[r['instance_id']].append((r['path'], r['function'], int(r['start_line']), int(r['end_line'])))
    labels = {}
    for table in rows:
        for r in table:
            arm = ARMS.get(r.get('condition') or r['level'] + '_unknown')
            if arm:
                k = r['instance_id'], arm
                assert k not in labels
                labels[k] = r
    raw = read_archive(blob)
    assert len(counts) == 413 and len(labels) == 413*5 and len(raw) == 2029
    assert labels.keys() - raw.keys() == {k for k, r in labels.items()
                                          if r['source'].startswith('identical_prompt_')}
    assert raw.keys() <= labels.keys()
    data = []
    for i in sorted(counts):
        row = {a: check_record(i, raw[i, a], labels[i, a]) for a in 'BSWFL' if (i, a) in raw}
        assert len({v['prompt'] for v in row.values()}) == 1
        # One displayed outer function can contain two gold ranges.
        gold = targets[i]
        assert len(gold) == counts[i]
        outer = Counter((p, f) for p, f, l, h in gold if not any(
            q == p and a <= l <= h <= z and (a, z) != (l, h) for q, _, a, z in gold))
        g = outer.total()
        b, s, w = [Counter(row[a]['blocks']) for a in 'BSW']
        assert (b.total(), s.total(), w.total()) == (5, g+5, g+15)
        assert outer <= Counter(x[:2] for x in s.elements())
        assert s < w
        for a in 'FL':
            if a in row:
                full = Counter(row[a]['blocks'])
                assert full.total() == g+20 and (b | w) <= full
        if 'F' in row and 'L' in row:
            assert row['F']['blocks'][g:] + row['F']['blocks'][:g] == row['L']['blocks']
        # At least one of the two newly-generated placement arms exists per issue.
        protected = row['F']['blocks'][:g] if 'F' in row else row['L']['blocks'][-g:]
        assert Counter(x[:2] for x in protected) == outer and Counter(protected) <= s
        target = labels[i, 'B']
        assert int(target['all_targets']) == counts[i]
        covers = Counter(protected) <= b
        assert covers == (int(target['shown_targets']) == counts[i])
        paths = {p for p, _, _ in b}
        row.update(repo=i.rsplit('-', 1)[0], common=(s & b).total(),
                   covers=covers, all_paths={p for p, _ in outer} <= paths,
                   multi=counts[i] > 1, nested=g < counts[i])
        data.append(row)
    return data


def policy(row, name):
    """One arm, X>Y on empty extracted patch, or X+Y oracle for the two saved patches."""
    x = row[name[0]]
    calls = [x]
    if len(name) > 1 and (name[1] == '+' or not x['patch']):
        calls.append(row[name[2]])
    return calls


def solves(row, name):
    return any(x['passed'] for x in policy(row, name))


def score(rows, name):
    calls = [x for r in rows for x in policy(r, name)]
    i, h, o = (sum(x[k] for x in calls) for k in ('inp', 'hit', 'out'))
    n = sum(solves(r, name) for r in rows)
    cold = (.15*i + .60*o)/1e6
    return dict(passed=n, calls=len(calls), input=i, hits=h, output=o,
                cold_usd=round(cold, 6), recorded_cache_usd=round(cold-.147*h/1e6, 6),
                cold_usd_per_pass=round(cold/n, 6) if n else None,
                length=sum(x['clipped'] for x in calls), tested=sum(x['patch'] for x in calls),
                summed_test_seconds=round(sum(x['wall'] for x in calls), 2))


def compare(rows, baseline, alt):
    """Paired change, resampling repositories as intact clusters, issue weighting."""
    groups = defaultdict(list)
    for r in rows:
        groups[r['repo']].append(int(solves(r, alt))-int(solves(r, baseline)))
    clusters = [(sum(g), len(g)) for g in groups.values()]
    delta, n = sum(s for s, _ in clusters), len(rows)
    diffs = Counter(d for g in groups.values() for d in g)
    rng = Random(20261225)
    draws = []
    for _ in range(N):
        s, sizes = zip(*rng.choices(clusters, k=len(clusters)))
        draws.append(100*sum(s)/sum(sizes))
    draws.sort()
    loo = [100*(delta-s)/(n-size) for s, size in clusters]
    return dict(gains=diffs[1], losses=diffs[-1], delta_pp=round(100*delta/n, 2),
                cluster_95_pp=[round(draws[j], 2) for j in (N//40, N-N//40-1)],
                leave_one_repo_out_pp=[round(min(loo), 2), round(max(loo), 2)])


def summary(rows, arms, comparisons):
    return dict(n=len(rows), repos=len({r['repo'] for r in rows}),
                shared_blocks=dict(sorted(Counter(r['common'] for r in rows).items())),
                scores={a: score(rows, a) for a in arms.split()},
                contrasts={f'{a} to {b}': compare(rows, a, b) for a, b in comparisons})


def detail(rows):
    return dict(n=len(rows), B_empty=sum(not r['B']['patch'] for r in rows),
                S_empty=sum(not r['S']['patch'] for r in rows),
                **{a: sum(solves(r, a) for r in rows) for a in 'B S W B>S S>B S>W S+B S+W'.split()})


def rescue(rows, x, y):
    # Where a supplementary answer is correct and the primary is not, how
    # many differences survive removing clipped or unextractable answers?
    wins = [r for r in rows if r[y]['passed'] and not r[x]['passed']]
    both_stop = [r for r in wins if not r[x]['clipped'] and not r[y]['clipped']]
    return dict(n=len(wins), empty=sum(not r[x]['patch'] for r in wins),
                both_stopped=len(both_stop),
                both_stopped_and_tested=sum(r[x]['patch'] for r in both_stop))


def main():
    data = load()
    partial = [r for r in data if 0 < r['common'] < 5]
    both = [r for r in data if 'F' in r and 'L' in r]
    assert len(both) == 377
    out = dict(source=SRC, archive_sha256=OID, bootstrap_draws=N,
               records=sum(1 for r in data for a in 'BSWFL' if a in r),
               nested_targets=sum(r['nested'] for r in data),
               tested=sum(r[a]['patch'] for r in data for a in 'BSWFL' if a in r),
               median_test_seconds=round(median(r[a]['wall'] for r in data for a in 'BSWFL'
                                                if a in r and r[a]['patch']), 3))
    for tag, rows in [('all', data), ('partial', partial)]:
        out[tag] = summary(rows, 'B S W B>S S>B S>W S+B S+W',
                           [('B', 'S'), ('S', 'W'), ('S', 'B>S'), ('S>B', 'S>W'), ('S+B', 'S+W')])
        out[tag]['by_B_target_presence'] = {str(k): detail([r for r in rows if r['covers']==k])
                                             for k in (True, False)}
        out[tag]['B_incomplete'] = {k: detail([r for r in rows if not r['covers'] and r['all_paths']==v])
                                   for k, v in [('all_target_files', True), ('missing_file', False)]}
        out[tag]['unique_wins'] = {x+' to '+y: rescue(rows, x, y) for x, y in ('BS', 'SB', 'SW', 'WS')}
    out['permutation_control'] = summary(both, 'B S W F L B>S S>B F>L S+B S+W F+L',
                                         [('F', 'L'), ('F>L', 'S>B'), ('F+L', 'S+B'), ('F+L', 'S+W')])
    out['permutation_control']['unique_wins'] = {'F to L': rescue(both, 'F', 'L'),
                                                 'L to F': rescue(both, 'L', 'F')}
    out['overlap_strata'] = {str(k): detail([r for r in data if r['common']==k]) for k in range(6)}
    out['by_target_count'] = {k: detail([r for r in data if r['multi']==v])
                              for k, v in [('one', False), ('several', True)]}
    path = Path(__file__).with_name('paired.json')
    path.write_text(json.dumps(out, indent=2)+'\n')
    print('Verified', out['records'], 'responses,', out['tested'], 'scored patches;', path)


if __name__ == '__main__':
    main()
