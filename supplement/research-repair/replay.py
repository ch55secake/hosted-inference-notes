# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==1.4.4", "tokenizers==0.23.3"]
# ///
"""Paired replay of public repair records. Run with uv run --no-project replay.py.
Only aggregate JSON to stdout. --cache reads optional local files without writing.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from statistics import median
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import duckdb
from tokenizers import Tokenizer

from gemini import added_lines, audit, compact, delta, gemini, observable, rank


REV = '1d2eba147b25d167110114b775c2c85e04eebf43'
GH = f'https://media.githubusercontent.com/media/buaabarty/beyond-localization/{REV}/archives/'
HF = 'https://huggingface.co/datasets/princeton-nlp/SWE-bench_'
TOK = 'https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash/resolve/60d8d70770c6776ff598c94bb586a859a38244f1/tokenizer.json'
ZEN = 'https://zenodo.org/api/records/23133980/files/runs-interventions.zip/content'
SOURCES = {
    'system_runs_deepseek.tgz': (GH + 'system_runs_deepseek.tar.gz', 'fa6e6770f97d85ee9303a726edb8df066b19effac13e6a52308a31b4c97b4bac'),
    'native_candidates_deepseek.tgz': (GH + 'native_candidates_deepseek.tar.gz', '7dbdb7267116ffc26ac97bd84632843ee19ebab3e756b0778c8327ea8c1070e8'),
    'system_runs_qwen.tgz': (GH + 'system_runs_qwen.tar.gz', 'ce313637c7e9cd76cd0492f163c942e5c242c07ab195831f4d93c871d09bda3e'),
    'native_candidates.tgz': (GH + 'native_candidates.tar.gz', '97b39cfbd5328d6cd95cfbbeb23e1d487796422c4f5710b26b5988bce815dc8f'),
    'native_candidates_qwen_verified.tgz': (GH + 'native_candidates_qwen_verified.tar.gz', 'f7ffac955a526e44e5ca50e17cc3df33396ee5319038fd6df53f12aa10c32007'),
    'Lite.parquet': (HF + 'Lite/resolve/6ec7bb89b9342f664a54a6e0a6ea6501d3437cc2/data/test-00000-of-00001.parquet', '7a21f37b8bc179c7db5beeb14e88ac538ba283455c776e6b2535bbfb6e3551b4'),
    'Verified.parquet': (HF + 'Verified/resolve/c104f840cc67f8b6eec6f759ebc8b2693d585d4a/data/test-00000-of-00001.parquet', 'a45b1fe4e2f0c8390b2b2938ac83e92ed5979000856808f3679c07812e9e6dcd'),
    'tokenizer.json': (TOK, '8f9f37ca37fdc4f5fd36d5cf4d3b0e8392edb4e894fd10cc0d70b4957c8633cf'),
    'runs-interventions.zip': (ZEN, 'f2eccc5efd737866e97d5ca785bdd7a41a0983a4b4c36e6df8fa6d70a4e638ac'),
}
ARMS = dict(oracle_locations='O', graph_evidence='G', native_localization='N',
            other_issue_evidence='W', filler='F')
KG = dict(native_localization='K', oracle_locations='J')
BEGIN = '--- BEGIN EXTRA CONTEXT (KGCompass) ---\n'
END = '--- END EXTRA CONTEXT (KGCompass) ---\nIMPORTANT: Follow the output format instructions below.\n\n'
METHOD = re.compile(r'^### (\S+)\n- signature : ([^\n]*)\n- start_line : (\d+)\n- end_line : (\d+)\n', re.M)


def inputs():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--deepseek', type=Path, help='local system_runs_deepseek.tar.gz')
    args = parser.parse_args()

    def read(name):
        url, digest = SOURCES[name]
        path = args.cache / name if args.cache else None
        if name == 'system_runs_deepseek.tgz' and args.deepseek:
            path = args.deepseek
        if path and path.exists():
            data = path.read_bytes()
        else:
            with urlopen(url, timeout=240) as response:
                data = response.read()
        assert sha256(data).hexdigest() == digest, name
        return name, data
    with ThreadPoolExecutor(4) as pool:
        return dict(pool.map(read, SOURCES))


def reference_data(files):
    refs = {}
    lite = set()
    with TemporaryDirectory() as tmp, duckdb.connect(':memory:') as db:
        for name in ['Verified.parquet', 'Lite.parquet']:
            path = Path(tmp, name)
            path.write_bytes(files.pop(name))
            for i, text, hints, diff in db.execute(
                    'SELECT instance_id,problem_statement,hints_text,patch FROM read_parquet(?)',
                    [str(path)]).fetchall():
                if name.startswith('Lite'):
                    lite.add(i)
                refs[i] = text, hints, diff
    assert len(lite) == 300
    return refs, lite


def members(blob):
    with tarfile.open(fileobj=BytesIO(blob), mode='r|gz') as archive:
        for m in archive:
            if m.isfile():
                yield m.name.split('/'), archive.extractfile(m).read()


def tests(i, patch, raw):
    assert bool(patch) == bool(raw)
    if not patch:
        return dict(ok=False, patch=False, seconds=0, timeout=False)
    d = json.loads(raw)
    assert d['process_exit'] == 0 and d['instance_id'] == i
    assert d['patch_sha256'] == sha256(patch).hexdigest()
    timeout = d['status'] == 'official_test_timeout'
    if timeout:
        assert d['wall_seconds'] >= 600
        passed = False
    else:
        assert d['status'] == 'scored'
        result = d['report'][i]
        f, p = (result['tests_status'][key] for key in ('FAIL_TO_PASS', 'PASS_TO_PASS'))
        passed = bool(f['success']) and not (f['failure'] or p['failure'])
        assert passed == d['resolved'] == result['resolved']
    return dict(ok=passed, patch=True, seconds=d['wall_seconds'], timeout=timeout)


def usage(u):
    return u['prompt_tokens'], u['completion_tokens']


def systems(blob, qwen=False):
    data = defaultdict(lambda: defaultdict(dict))
    for parts, raw in members(blob):
        system, group, name, *rest = parts
        if system == 'kgcompass' and group == 'usage':
            for b in raw.splitlines():
                u = json.loads(b)
                assert u['status'] == 'ok' and u['returned_model'] == ('qwen' if qwen else 'deepseek-flash')
                if not qwen:
                    assert u['utc'].startswith('2026-11-30')
                key = {'llm_loc': 'locK', 'rb': 'K', 'ro': 'J'}[u['stage']]
                data[u['instance_id']][key]['usage'] = usage(u)
                data[u['instance_id']][key]['clip'] = u['finish_reason'] == 'length'
        elif system == 'agentless' and group == 'localization':
            if not qwen and rest[0] in ('file_level.jsonl', 'file_level_irrelevant.jsonl'):
                data[name]['locN'][rest[0]] = usage(json.loads(raw)['file_traj']['usage'])
            elif rest[0] == 'edit_location_samples.jsonl':
                loc = json.loads(raw)
                data[name]['locations'] = loc
                if not qwen:
                    related, = loc['related_loc_traj']
                    data[name]['locN']['related'] = usage(related['usage'])
                    data[name]['locN']['edit'] = usage(loc['edit_loc_traj']['usage'])
        elif len(parts) == 4 and group in (ARMS if system == 'agentless' else KG):
            key = (ARMS if system == 'agentless' else KG)[group]
            data[name][key][rest[0]] = raw
    return data


def native_candidates(blob, data):
    for parts, raw in members(blob):
        if parts[0] == 'inputs':
            for line in raw.splitlines():
                x = json.loads(line)
                r = data[x['instance_id']]
                loc = r['locations']
                assert all(x[k] == loc[k] for k in ('found_files', 'found_edit_locs'))
                r['same_related'] = x['found_related_locs'] == loc['found_related_locs']
            continue
        if '__A' not in parts[1]:
            continue
        task, suffix = parts[1].split('__', 2)[2].rsplit('__', 1)
        if suffix.split('.')[0] != 'A':
            continue
        key = parts[2] if parts[0] == 'responses' else {'patches': 'patch.diff', 'evaluations': 'report.json'}[parts[0]]
        a = data[task]['A']
        if key in a and key in ('output.txt', 'patch.diff'):
            assert a[key] == raw  # Lite/Verified overlap, never count twice.
        a[key] = raw


def check_candidate(r, row, token_count):
    a = r['A']
    req = json.loads(a['request.json'])
    text = req['messages'][1]['content']
    code = text.split('--- BEGIN FILE ---\n```\n')[1].split('```\n--- END FILE ---')[0]
    paths = set(re.findall(r'^### (\S+)\nCandidate ', code, re.M))
    # This signal comes from the native localization stage, not the presence
    # of an archived prompt, the resulting patch, or a ground-truth file list.
    files = r['locations']['found_files']
    locs = r['locations']['found_edit_locs']
    proposed = {p for p in files if any(line.strip() for line in locs.get(p, []))}
    assert paths <= set(files)
    row['empty_first'] = files[0] not in proposed
    row['later'] = bool(proposed - {files[0]})
    modified = set(re.findall(r'^--- a/(\S+)', a.get('patch.diff', b'').decode(), re.M))
    row['modified_proposed'] = bool(proposed & modified)
    row['modified_first'] = files[0] in modified
    def wrapper(s):
        return (s.split('--- BEGIN FILE ---')[0].replace('\r', '').strip(),
                s.split('--- END FILE ---')[-1].strip())
    assert wrapper(text) == wrapper(r['O']['prompt.txt'].decode())
    n = r['N'].get('prompt.txt', b'').decode()
    if n:
        assert wrapper(text) == wrapper(n)
        nc = n.split('--- BEGIN FILE ---\n```\n')[1].split('```\n--- END FILE ---')[0]
        assert set(re.findall(r'^### (\S+)\n', nc, re.M)) == {files[0]}
        row['same_files'] = paths == {files[0]}
    row['same_related'] = r['same_related']
    row['missing_N'] = not n
    row['missing_A'] = 'response.json' not in a
    if row['missing_A']:
        assert token_count is None and not row['A']['patch']
        return
    res = json.loads(a['response.json'])
    reply, = res['choices']
    assert reply['message']['content'].encode() == a['output.txt']
    if token_count is None:
        assert res['model'] == 'Qwen/Qwen3-Coder-30B-A3B-Instruct' and not res.get('synthetic')
        return
    assert req['model'] == res['model'] == 'deepseek-flash'
    assert (req['temperature'], req['max_tokens'], req['extra_body']['thinking']['type']) == (0, 8192, 'disabled')
    assert datetime.fromtimestamp(res['created'], timezone.utc).date().isoformat() in ('2026-11-30', '2026-12-01')
    row['A'].update(usage=usage(res['usage']), clip=reply['finish_reason'] == 'length')
    row['A']['retokenized'] = token_count(text), token_count(reply['message']['content'])


def hunk(diff):
    file = re.search(r'^--- a/(.+)$', diff, re.M)[1]
    m = re.search(r'^@@ -(\d+)(?:,(\d+))? \+', diff, re.M)
    start = int(m[1])
    return file, start, start + int(m[2] or 1) - 1


def packet(r, row, ref, qwen):
    o = r['O']['prompt.txt'].decode()
    for arm in 'GFW':
        before, tail = r[arm]['prompt.txt'].decode().split(BEGIN)
        extra, after = tail.split(END)
        if qwen:
            assert (before + after).strip() == o.replace('\r', '').strip()
        else:
            assert before + after == o
        if arm == 'G':
            graph = extra
    oracle = json.loads(r['J']['locations.json'])['related_entities']
    native = json.loads(r['K']['locations.json'])['related_entities']
    assert oracle['issues'] == native['issues']
    first = oracle['methods'][0]
    m = METHOD.search(graph)
    assert first['path'][0]['description'] == 'oracle' and not m[2]
    assert (m[1], int(m[3]), int(m[4])) == hunk(ref[2]) == (
        first['file_path'], first['start_line'], first['end_line'])
    assert first['source_code'] in o
    head = graph[:m.start()]
    root, top = rank(native['issues'])[:2]
    assert root['issue_id'] == 'root'
    shown = [root, top] if top['similarity'] > .1 else [root]
    assert compact(head) == compact('## KGCompass Issue\n' + '\n\n'.join(
        f"### {x['title']}\n{x['content']}" for x in shown))
    row['head_hash'] = sha256(head.encode()).digest()
    row['n_methods'] = len(METHOD.findall(graph))
    row['native_span'] = any((x['file_path'], x['start_line'], x['end_line']) == hunk(ref[2])
                             for x in native['methods'])
    row['shown'] = len(shown) == 2
    row.update(observable(root, top), **audit(root, top, ref))
    assert not row['gate'] or row['shown']
    repo, num = row['id'].rsplit('-', 1)
    pr = re.compile(r'github\.com/' + re.escape(repo.replace('__', '/')) + '/pull/' + num + r'\b', re.I)
    row['own_pr'] = bool(pr.search(head))
    row['new_pr'] = row['own_pr'] and not pr.search(o)
    row['new_line'] = {s for s in row['lines'] if s in compact(head) and s not in compact(o)}
    for k in 'OGFW':
        row[k]['line_in_patch'] = bool(row['new_line'] & added_lines(r[k]['patch.diff'].decode()))
    if not qwen:
        row['matched'] = r['N'].get('prompt.txt') == r['O']['prompt.txt']
        row['same_reply'] = r['N'].get('response.txt') == r['O']['response.txt']
        row['same_patch'] = r['N']['patch.diff'] == r['O']['patch.diff']


def load(data, refs, lite, token_count=None):
    qwen = token_count is None
    rows = []
    for task in sorted(data):
        r = data[task]
        row = dict(id=task, repo=task.rsplit('-', 1)[0], lite=task in lite)
        for k in 'NOGFWKJA':
            if k not in r:
                continue
            v = r[k]
            diff = v.get('patch.diff', b'')
            if 'patch.jsonl' in v:
                diff = (json.loads(v['patch.jsonl'])['model_patch'] or '').encode()
            entry = row[k] = tests(task, diff, v.get('report.json'))
            if k in 'KJ':
                if not qwen:
                    entry.update(usage=v['usage'], clip=v['clip'])
            elif qwen and k != 'A':
                u = json.loads(v['request.json']) if 'request.json' in v else {}
                entry['overflow'] = u.get('finish_reason') == 'context_overflow'
            elif k != 'A':
                assert ('prompt.txt' in v) == ('response.txt' in v)
                entry['usage'] = tuple(token_count(v[x].decode()) if x in v else 0
                                       for x in ('prompt.txt', 'response.txt'))
        if not qwen:
            row['locN'] = tuple(map(sum, zip(*r['locN'].values())))
            assert len(r['locN']) == 4 and all(a > 0 for a, b in r['locN'].values())
            if 'locK' in r:
                row['locK'] = r['locK']['usage']
        check_candidate(r, row, token_count)
        if 'G' in r:
            packet(r, row, refs[task], qwen)
        rows.append(row)
    assert len(rows) == 413
    return rows


def plan(r, policy):
    """Select only on retrieved text, availability of a prompt, or patch extraction."""
    if policy == 'screen':
        return ['G' if r['gate'] else 'O']
    if policy == 'body':
        return ['G' if r['overlap'] else 'O']
    if policy == 'native_screen':
        return ['K' if r['gate'] else 'N']
    if policy in ('M', 'M_K'):
        alt = 'A' if policy == 'M' else 'K'
        return [alt if r['empty_first'] else 'N']
    first, *retry = policy.split('>')
    return [first, *retry] if not r[first]['patch'] else [first]


def passes(r, policy, cap=None):
    if isinstance(cap, dict):
        cap = cap[r['repo']]
    return any(r[k]['ok'] and (not cap or r[k]['usage'][1] <= cap) for k in plan(r, policy))


def compare(group, first, second, a_cap=None, b_cap=None):
    return delta(group, lambda r: int(passes(r, second, b_cap)) - int(passes(r, first, a_cap)))


def usd(inp, out):
    return round((.15 * inp + .60 * out) / 1e6, 6)


def bill(group, policy, cap=None):
    counts = Counter()
    for r in group:
        chosen = plan(r, policy)
        limit = cap[r['repo']] if isinstance(cap, dict) else cap
        counts['passes'] += passes(r, policy, limit)
        # "screen" needs issue retrieval for every row. Charge KG model localization
        # even for the bypasses as a conservative sensitivity, never as a graph price.
        graph = policy in ('screen', 'body', 'native_screen') or any(k in 'GKJ' for k in chosen)
        if graph:
            counts['graph_lookups'] += 1
        agentless = policy == 'M_K' or any(k in 'ANOGFW' for k in chosen)
        for needed, loc, calls in [(graph, 'locK', 1), (agentless, 'locN', 4)]:
            if needed:
                counts['loc_calls'] += calls
                counts['loc_in'] += r[loc][0]
                counts['loc_out'] += r[loc][1]
        for k in chosen:
            entry = r[k]
            inp, out = entry['usage']
            counts['repair_calls'] += bool(inp)
            counts['repair_in'] += inp
            counts['repair_out'] += min(out, limit) if limit else out
            if limit and out > limit:
                counts['discarded'] += 1
            else:
                counts['tested'] += entry['patch']
                counts['test_s'] += entry['seconds']
    counts['test_s'] = round(counts['test_s'], 2)
    counts['repair_usd'] = usd(counts['repair_in'], counts['repair_out'])
    counts['with_loc_usd'] = usd(counts['repair_in'] + counts['loc_in'], counts['repair_out'] + counts['loc_out'])
    return dict(counts)


def contrast(rows, policies, comparisons):
    return dict(n=len(rows), estimates={k: bill(rows, k) for k in policies.split()},
                paired={b + ' vs ' + a: compare(rows, a, b) for a, b in comparisons})


def budget_replay(rows):
    """Calibrate a cost ceiling on other projects' lengths only, unpriced graph absent.
    A clipped response always fails. No inference about correctness from a prefix.
    """
    def spend(group, policy, cap):
        return sum(r[k]['usage'][0] + 4 * min(r[k]['usage'][1], cap)
                   for r in group for k in plan(r, policy))
    caps = {}
    for repo in sorted({r['repo'] for r in rows}):
        train = [r for r in rows if r['repo'] != repo]
        budget = spend(train, 'N', 8192)
        caps[repo] = max(t for t in range(1024, 8193, 1024) if spend(train, 'M', t) <= budget)
    base, revised = bill(rows, 'N'), bill(rows, 'M', caps)
    d_in = revised['repair_in'] - base['repair_in']
    saved_out = base['repair_out'] - revised['repair_out']
    return dict(cap_folds=Counter(caps.values()), cap_tasks=Counter(caps[r['repo']] for r in rows),
                n=len(rows), M=revised, N=base, M_vs_N=compare(rows, 'N', 'M', None, caps),
                N_same_cap=bill(rows, 'N', caps), A_same_cap=bill(rows, 'A', caps),
                min_output_input_rate_ratio=round(d_in / saved_out, 4),
                output_slack_at_4x=saved_out - d_in / 4,
                check_A_measured=list(map(sum, zip(*(r['A']['usage'] for r in rows)))),
                check_A_retokenized=list(map(sum, zip(*(r['A']['retokenized'] for r in rows)))))


def first_file(rows):
    switched = [r for r in rows if r['empty_first']]
    wins = [r for r in switched if r['A']['ok']]
    assert all(r['missing_N'] and r['same_related'] for r in switched)
    return dict(n=len(rows), switched=len(switched), later=sum(r['later'] for r in switched),
                absent_N=sum(r['missing_N'] for r in rows), absent_A=sum(r['missing_A'] for r in rows),
                wins=len(wins), wins_with_later=sum(r['later'] for r in wins),
                wins_editing_proposed=sum(r['modified_proposed'] for r in wins),
                wins_editing_first=sum(r['modified_first'] for r in wins),
                passes={k: sum(passes(r,k) for r in rows) for k in ('N','A','M')},
                M_vs_N=compare(rows, 'N', 'M'))


def random_screen(non):
    """Expected allocation with identical request counts per repo but random issue choice."""
    groups = defaultdict(list)
    for r in non:
        groups[r['repo']].append(r)
    passed, repair = 0, 0
    for g in groups.values():
        f = sum(r['gate'] for r in g) / len(g)
        for k, weight in [('G', f), ('O', 1-f)]:
            passed += weight * sum(r[k]['ok'] for r in g)
            repair += weight * sum(r[k]['usage'][0] + 4*r[k]['usage'][1] for r in g)
    return dict(expected_passes=round(passed, 2), expected_repair_usd=round(repair * .15 / 1e6, 6))


def by_evidence(data, qwen):
    def describe(group):
        hist = Counter(int(r['G']['ok']) - int(r['O']['ok']) for r in group)
        return dict(n=len(group), **{k: sum(r[k]['ok'] for r in group) for k in 'NOKJGFW'},
                    gains=hist[1], losses=hist[-1])
    non = [r for r in data if r['repo'] != 'django__django']
    out = {}
    for k, group in [
        ('all', data), ('non_django', non), ('matching_discussion', [r for r in non if r['gate']]),
        ('same_title_no_discussion', [r for r in non if r['title'] and not r['comments']]),
        ('different_title', [r for r in non if not r['title']]),
        ('other', [r for r in non if not r['gate']]),
        ('exact_hints', [r for r in non if r['gate'] and r['exact']]),
        ('matching_without_gold_line', [r for r in non if r['gate'] and not r['lines']]),
        ('matching_outside_lite', [r for r in non if r['gate'] and not r['lite']]),
        ('other_outside_lite', [r for r in non if not r['gate'] and not r['lite']]),
        ('self80', [r for r in data if r['overlap']]), ('not_self80', [r for r in data if not r['overlap']]),
        ('own_pr_link', [r for r in data if r['own_pr']]),
        ('gold_line_new_to_O', [r for r in data if r['new_line']]),
    ]:
        d = out[k] = describe(group)
        if k in ('all', 'matching_discussion', 'other', 'matching_outside_lite', 'exact_hints'):
            d['G_vs_O'] = compare(group, 'O', 'G')
        if k == 'gold_line_new_to_O':
            d['passed_and_includes_line'] = {a: sum(r[a]['ok'] and r[a]['line_in_patch'] for r in group)
                                             for a in 'OGFW'}
    out['screen_vs_O'] = compare(non, 'O', 'screen')
    out['screen_vs_G'] = compare(non, 'G', 'screen')
    out['native_screen_vs_N'] = compare(non, 'N', 'native_screen')
    out['non_django_screen_passes'] = {k: sum(passes(r,k) for r in non)
                                       for k in ('screen', 'native_screen', 'O>G', 'G>O')}
    out['screen_vs_O_outside_lite'] = compare([r for r in non if not r['lite']], 'O', 'screen')
    if not qwen:
        out['non_django_bills'] = {k: bill(non, k) for k in ('O', 'screen', 'G', 'O>G', 'G>O', 'N', 'native_screen')}
        out['random_screen_same_counts_by_repo'] = random_screen(non)
        out['screen_vs_G>O'] = compare(non, 'G>O', 'screen')
        out['screen_vs_O>G'] = compare(non, 'O>G', 'screen')
    return out


def analyze(files):
    refs, lite = reference_data(files)
    tok = Tokenizer.from_str(files.pop('tokenizer.json').decode())
    raw = systems(files.pop('system_runs_deepseek.tgz'))
    native_candidates(files.pop('native_candidates_deepseek.tgz'), raw)
    native = load(raw, refs, lite, lambda s: len(tok.encode(s, add_special_tokens=False).ids))
    del raw
    raw = systems(files.pop('system_runs_qwen.tgz'), True)
    for name in ('native_candidates.tgz', 'native_candidates_qwen_verified.tgz'):
        native_candidates(files.pop(name), raw)
    q = load(raw, refs, lite)
    del raw
    ds = [r for r in native if 'G' in r]
    qw = [r for r in q if 'G' in r]
    assert len(ds) == len(qw) == 411
    assert all(r['id'] == s['id'] and r['head_hash'] == s['head_hash'] for r, s in zip(ds, qw))
    assert [sum(r[k]['ok'] for r in ds) for k in 'OGFW'] == [227, 253, 226, 225]
    assert [sum(r[k]['ok'] for r in qw) for k in 'OGFW'] == [176, 200, 163, 175]
    same = [r for r in ds if r['matched']]
    absent = [r for r in native if not r['N']['usage'][0]]
    present = [r for r in native if r['N']['usage'][0]]
    out = dict(sources={url: digest for url, digest in SOURCES.values()},
               paired_bootstrap=dict(seed=20261225, samples=10000, cluster='repository', sensitivity='issue'),
               gemini=gemini(files.pop('runs-interventions.zip'), refs, {r['id'] for r in ds}))
    out['audit'] = dict(first_gold_hunk=len(ds), also_first_gold_hunk_qwen=len(qw),
                       original_contains_first_span=len(ds), native_K_contains_exact_range=sum(r['native_span'] for r in ds),
                       methods_median=median(r['n_methods'] for r in ds),
                       second_shown=sum(r['shown'] for r in ds), own_pr=sum(r['own_pr'] for r in ds),
                       own_pr_new=sum(r['new_pr'] for r in ds), link_non_django=sum(
                           r['own_pr'] and r['repo'] != 'django__django' for r in ds),
                       gold_line=sum(bool(r['lines']) for r in ds), beyond_hints=sum(r['beyond_hints'] for r in ds),
                       lite=sum(r['lite'] for r in ds), timeouts_DS=sum(r[k]['timeout'] for r in ds for k in 'NOGFWKJA'),
                       timeouts_qwen=sum(r[k]['timeout'] for r in qw for k in 'NOGFWKJ'),
                       qwen_overflow={k: sum(r[k]['overflow'] for r in qw) for k in 'OGFW'})
    out['deepseek'] = by_evidence(ds, False)
    out['qwen'] = by_evidence(qw, True)
    out['oracle'] = contrast(ds, 'O G J O>G G>O J>O O>J body', [('G', 'J>O'), ('G>O', 'J>O'), ('O', 'body')])
    out['qwen_oracle'] = {k: sum(passes(r, k) for r in qw) for k in ('O', 'G', 'J', 'J>O', 'G>O', 'O>G')}
    out['equal_prompt'] = dict(**contrast(same, 'N O G N>O N>G N>F N>W O>N O>G',
                                           [('N','O'), ('O','G'), ('N>O','N>G')]),
                               same_reply=sum(r['same_reply'] for r in same),
                               same_patch=sum(r['same_patch'] for r in same))
    out['native_all'] = dict(**contrast(native, 'N A M N>A A>N', [('N','A'), ('N','M')]),
                             same_related=sum(r['same_related'] for r in native),
                             same_files=sum(r['same_files'] for r in present),
                             absent_prompt=len(absent), rescued_absent=sum(r['A']['ok'] for r in absent),
                             present_prompt_contrast=compare(present, 'N', 'A'),
                             A_capped_by_api=sum(r['A']['clip'] for r in native))
    out['first_file'] = dict(deepseek=first_file(native), qwen=first_file(q))
    out['native_common'] = contrast(ds, 'N K A M M_K N>K K>N N>A A>N',
                                    [('N','K'), ('M','M_K'), ('N>A','N>K'), ('A>N','K>N')])
    out['native_budget'] = budget_replay(native)
    out['cap_sensitivity'] = {
        str(cap): dict(**{k: bill(native, k, cap) for k in 'NAM'},
                       M_vs_N_same_cap=compare(native,'N','M',cap,cap),
                       M_vs_N_original=compare(native,'N','M',None,cap))
        for cap in (2048, 3072, 4096)}
    return out


if __name__ == '__main__':
    print(json.dumps(analyze(inputs()), indent=2, allow_nan=False))
