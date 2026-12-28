"""Replay placement on symbolic, length-preserving rows of the public tasks.

Default mode is data-only. A separate, optional macOS client driver uses these
generated text files with an isolated local receiver. No source files are needed.
"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "study"))
from placement import Edit, Refused, apply, compile_patch, normalized


def read(name):
    return json.loads((ROOT / "results" / (name + ".json")).read_bytes())


def symbols(file):
    """Generate distinct ASCII names of the specified byte length within this file."""
    counts = Counter()
    answer = []
    for code in file["symbols"]:
        n, flag = divmod(code, 3)
        assert 0 <= n <= 100000
        if n == 0:
            assert flag == 1
            name = ""
        else:
            # All nonempty lines in these cases have no trailing whitespace.
            assert flag == 0
            k = counts[n]
            letters = ""
            while True:
                k, d = divmod(k, 26)
                letters += chr(97 + d)
                if not k:
                    break
            name = letters.ljust(n, "a")
            assert len(name) == n
            counts[n] += 1
        answer.append(name)
    assert len(answer) == len(set(answer))
    return answer


def data(lines):
    return "".join(s + "\n" for s in lines).encode()


def make_case(files, record, trial, stage):
    before, after, displayed, edits = {}, {}, {}, {}
    for j, (fi, delta, *views) in enumerate(record):
        f = files[fi]
        table = symbols(f)
        seq = tuple(table[x] for x in f["lines"])
        assert 5 <= f["width"] <= 256 and j < 26
        path = chr(97 + j) * (f["width"] - 4) + ".txt"
        known = {k: seq[k] for a, b in views[stage] for k in range(a, b)}
        ops = []
        pos = 0
        dest = []
        for i, end, values in delta:
            assert pos <= i <= end <= len(seq)
            new = tuple(table[v] for v in values)
            dest.extend(seq[pos:i])
            dest.extend(new)
            pos = end
            if trial:
                ops.append(Edit(i, end, new))
        dest.extend(seq[pos:])
        if not trial:
            ops = normalized(seq, tuple(dest), known)
        assert apply(seq, ops) == tuple(dest)
        before[path] = data(seq)
        after[path] = data(dest)
        displayed[path] = known
        edits[path] = ops
    return before, after, displayed, edits


def replay(client=None, case=None):
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    db = read("symbols")
    transfer = read("transfer")
    trials = read("proposal_placement")
    native = read("native")
    observed = read("observed")
    assert set(db["cases"]) == set(transfer)
    counts = Counter()
    for task, records in db["cases"].items():
        assert set(records) == set(transfer[task]) | ({"trial"} if task in trials else set())
        if case and task != case:
            continue
        for tag, rec in records.items():
            trial = tag == "trial"
            label = "trial" if trial else "historical"
            counts[label + "_cases"] += 1
            cache = {}
            for stage, point in enumerate(["earliest"] if trial else ["earliest", "complete"]):
                orig, target, shown, ops = make_case(db["files"], rec, trial, stage)
                versions = {p: sha256(x).hexdigest() for p, x in orig.items()}
                expected = trials[task] if trial else transfer[task][tag][point]
                for rule in ("bare", "three", "grow", "marker"):
                    r = expected[rule]
                    counts["comparisons"] += 1
                    try:
                        body, out, marks = compile_patch(orig, versions, shown, ops, rule)
                    except Refused:
                        assert r is None
                        counts["refused"] += 1
                        continue
                    assert len(body.encode()) == r["size"]
                    assert marks == r["markers"]
                    assert (target == out) == r["exact" if trial else "correct"]
                    if trial:
                        evidence = native[task]["context" if rule == "three" else "bare"]
                        correct = len(out) if r["exact"] else evidence["matched"]
                    else:
                        z = observed[task][tag][point][rule]
                        assert z["predicted"] and z["ok"] and z["same"] == (target == out)
                        correct = r["files_correct"]
                    assert sum(out[k] == target[k] for k in out) == correct
                    if body in cache:
                        assert cache[body] == out
                    else:
                        if client:
                            client(orig, body, out)
                        cache[body] = out
                        counts[label + "_requests"] += 1
                        counts[label + "_different"] += int(out != target)
    if not case:
        assert counts["historical_requests"] == 238 and counts["trial_requests"] == 43
        assert counts["historical_different"] == 29 and counts["trial_different"] == 2
    assert counts["comparisons"]
    return dict(counts)


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True))
