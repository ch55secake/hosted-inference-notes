"""Score saved Gemini localization + repair runs. No model or upstream code runs."""
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from random import Random
import re
from statistics import mean
from zipfile import ZipFile


def compact(s):
    return ''.join(s.split())


def rank(nodes):
    return sorted(nodes, key=lambda n: n.get('similarity', 0), reverse=True)


def terms(s):
    # Token containment definition in the Nov 28 package's analysis/common.py.
    s = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', s.lower())
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)
    return set(re.findall('[a-z0-9_]{3,}', re.sub(r'https?://\\S+', ' ', s)))


def observable(root, top):
    """Only text available after retrieval, before localization or any answer."""
    title = bool(root['title'].strip()) and root['title'].strip().casefold() == top['title'].strip().casefold()
    comments = bool(re.search(r'^Comment by [^\r\n]+:\s*\S', top['content'], re.M))
    tokens = terms(root['content'])
    return dict(title=title, comments=comments, gate=title and comments,
                overlap=bool(tokens) and len(tokens & terms(top['content'])) >= .8 * len(tokens))


def added_lines(diff):
    return {compact(s[1:]) for s in diff.splitlines()
            if s.startswith('+') and not s.startswith('+++') and len(compact(s[1:])) >= 20}


def audit(root, top, reference):
    """Retrospective diagnostics only. Never used to route a request."""
    statement, hints, diff = reference
    body = re.sub(r'^Comment by [^\r\n]+:\s*', '', top['content'], flags=re.M)
    match = compact(body) == compact(root['content'] + hints)
    exact = match and compact(root['content']) in compact(statement) and bool(hints.strip())
    seen, text = compact(statement), compact(top['content'])
    hits = {s for s in added_lines(diff) if s in text and s not in seen}
    return dict(exact=exact, lines=hits, beyond_hints=any(s not in compact(hints) for s in hits))


def delta(rows, difference):
    """Pair by task, keeping all replies together within each repository."""
    clusters = defaultdict(list)
    ds = []
    for r in rows:
        d = difference(r)
        ds.append(d)
        clusters[r['repo']].append(d)
    groups = [(sum(d), len(d)) for d in clusters.values()]
    rng = Random(20261225)
    def draw():
        sums, ns = zip(*rng.choices(groups, k=len(groups)))
        return 100 * sum(sums) / sum(ns)
    draws = sorted(draw() for _ in range(10000))
    # Small, unbalanced repository counts: show an issue-level sensitivity as
    # well. Neither resampling scheme simulates a new provider or new decodes.
    by_issue = sorted(100 * sum(rng.choices(ds, k=len(ds))) / len(ds) for _ in range(10000))
    loo = [100 * (sum(ds) - s) / (len(ds) - n) for s, n in groups if n < len(ds)]
    return dict(gains=sum(d > 0 for d in ds), losses=sum(d < 0 for d in ds),
                pp=round(100 * mean(ds), 2), repos=len(groups),
                cluster95=[round(draws[249], 2), round(draws[9749], 2)],
                issue95=[round(by_issue[249], 2), round(by_issue[9749], 2)],
                leave_one_repo_out=[round(min(loo), 2), round(max(loo), 2)] if loo else None)


def entities(z, base, task, part):
    f = f'{base}tests/{task}_modified/{part}/{task}.json'
    return json.loads(z.read(f))['related_entities']


def volume(graph, final):
    # Count evidence characters only. The intervening model can change the repair
    # methods; measure both stages, not just savings from deleting the issue.
    def chars(items, *fields):
        return sum(len(x[field] or '') for x in items for field in fields)
    def issue_chars(d, loc):
        issues = rank(d['issues'])
        n = 3 if loc else 1 + int(len(issues) > 1 and issues[1].get('similarity', 0) > .1)
        return chars(issues[:n], 'title', 'content')
    return dict(issue_chars=issue_chars(graph, True) + issue_chars(final, False),
                source_chars=chars(rank(graph['methods'])[:20], 'source_code') +
                             chars(final['methods'], 'source_code'))


def load_runs(blob):
    runs = defaultdict(lambda: defaultdict(list))
    graphs = {}
    outcomes = defaultdict(set)
    with ZipFile(BytesIO(blob)) as z:
        for arm, suffix, count in [('keep', '-control', 2), ('drop', '', 5)]:
            for j in range(1, count + 1):
                base = f'runs/gemini-3-flash/non-django-deletion{suffix}/run-{j}/'
                log = json.loads(z.read(base + 'benchmark_results.json'))
                meta = log.pop('_metadata')
                run = meta['batch_eval_run_id']
                assert meta['started_at'][:10] in ('2026-08-22', '2026-08-23')
                report = json.loads(z.read(base + 'eval/kgcompass.' + run + '.json'))
                tested = {i for i, r in log.items() if r['stage'] == 'complete'}
                assert set(report['submitted_ids']) == set(report['completed_ids']) == tested
                assert not report['error_ids']
                assert set(report['resolved_ids']) == {i for i, r in log.items() if r['status'] == 'resolved'}
                assert len(log) == (186 if arm == 'keep' else 185)
                for task, r in log.items():
                    g = entities(z, base, task, 'kg_locations')
                    f = entities(z, base, task, 'final_locations')
                    assert g['issues'] == f['issues']
                    if (task, arm) in graphs:
                        assert graphs[task, arm] == g
                    else:
                        graphs[task, arm] = g
                    patch = b''
                    if task in tested:
                        pred = json.loads(z.read(base + 'predictions/' + task + '_pred.jsonl'))
                        assert pred['instance_id'] == task and pred['model_patch'].strip()
                        patch = sha256(pred['model_patch'].encode()).digest()
                        outcomes[task, patch].add(r['status'])
                    else:
                        assert r['stage'] == 'no_patch' and r['status'] == 'failed'
                    runs[task][arm].append(dict(ok=r['status'] == 'resolved', patch=patch,
                                                **volume(g, f)))
    unstable = {i for (i, _), v in outcomes.items() if len(v) > 1}
    return runs, graphs, unstable


def average(r, arm, field='ok'):
    return mean(x[field] for x in r[arm])


def choice(r, policy):
    if policy in ('keep', 'drop'):
        return policy
    return 'keep' if r[policy] else 'drop'


def summarize(rows, comparisons=False):
    keep = [sum(r['keep'][j]['ok'] for r in rows) for j in range(2)]
    drop = [sum(r['drop'][j]['ok'] for r in rows) for j in range(5)]
    out = dict(n=len(rows), keep=keep, drop=drop, keep_mean=mean(keep), drop_mean=mean(drop))
    if not comparisons:
        return out
    out['policies'] = policies = {}
    for p in ['keep', 'drop', 'title', 'overlap', 'gate']:
        def total(field):
            return round(sum(average(r, choice(r, p), field) for r in rows), 1)
        policies[p] = dict(kept=sum(choice(r, p) == 'keep' for r in rows), mean_passes=total('ok'),
                           issue_chars=total('issue_chars'), source_chars=total('source_chars'))
    # All 2x5 combinations of archived pipeline runs; these are NOT ten independent trials.
    by_run = [[sum((r['keep'][j] if r['gate'] else r['drop'][k])['ok'] for r in rows)
               for k in range(5)] for j in range(2)]
    out['gate_by_run_pair'] = by_run
    for a in ['keep', 'drop']:
        out['gate_minus_' + a] = delta(rows, lambda r: average(r, choice(r, 'gate')) - average(r, a))
    return out


def repeat(rows):
    # Start with one complete keep pipeline; reuse neither its answer nor its
    # localizations. Average over both orientations of the two keep runs.
    trials = Counter()
    for r in rows:
        for j, k in [(0, 1), (1, 0)]:
            first = r['keep'][j]
            if not first['patch']:
                trials['empty'] += 1
                trials['same_rescue'] += r['keep'][k]['ok']
                trials['changed_rescue'] += average(r, 'drop')
            trials['either_same'] += first['ok'] or r['keep'][k]['ok']
            trials['either_changed'] += first['ok'] or average(r, 'drop')
    return {k: round(v / 2, 2) for k, v in trials.items()}


def gemini(blob, references, december):
    runs, graphs, unstable = load_runs(blob)
    rows = []
    for task, pair in sorted(runs.items()):
        g = graphs[task, 'keep']
        others = [x for x in g['issues'] if x['issue_id'] != 'root']
        if 'drop' not in pair:
            assert not others
            continue
        assert len(pair['keep']) == 2 and len(pair['drop']) == 5
        top = rank(others)[0]
        issues = g['issues'].copy()
        issues.remove(top)
        assert dict(g, issues=issues) == graphs[task, 'drop']
        roots = [x for x in issues if x['issue_id'] == 'root']
        if not roots:
            continue
        root, = roots
        r = dict(repo=task.rsplit('-', 1)[0], single=len(others) == 1, shared=task in december,
                 unstable=task in unstable, **pair, **observable(root, top), **audit(root, top, references[task]))
        if r['gate']:
            assert top['similarity'] > .1
        rows.append(r)
    assert len(rows) == 181
    out = dict(covered=len(runs), paired=sum('drop' in v for v in runs.values()),
               different_status_same_patch_tasks=len(unstable),
               reviewed_patches=sum(bool(x['patch']) for r in runs.values() for arm in r.values() for x in arm),
               main=summarize(rows, True), no_patch_retry=repeat(rows))
    for name, test in [
        ('unambiguous', lambda r: not r['unstable']),
        ('no_substitution', lambda r: r['single']),
        ('in_december', lambda r: r['shared']),
        ('outside_december', lambda r: not r['shared']),
        ('matching_discussion', lambda r: r['gate']),
        ('other', lambda r: not r['gate']),
        ('matching_title_no_discussion', lambda r: r['title'] and not r['comments']),
        ('different_title', lambda r: not r['title']),
        ('exact_hints', lambda r: r['gate'] and r['exact']),
        ('exact_hints_no_substitution', lambda r: r['gate'] and r['exact'] and r['single']),
        ('matching_without_gold_line', lambda r: r['gate'] and not r['lines']),
    ]:
        group = [r for r in rows if test(r)]
        out[name] = summarize(group, name in ('unambiguous', 'no_substitution', 'outside_december'))
        if name in ('matching_discussion', 'exact_hints_no_substitution', 'matching_without_gold_line'):
            out[name]['keep_minus_drop'] = delta(group, lambda r: average(r, 'keep') - average(r, 'drop'))
    return out
