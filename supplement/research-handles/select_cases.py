# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Build a public, passive localization corpus. No shell or repository actions."""

import json
import re
import sys
from collections import Counter
from hashlib import file_digest, sha256
from pathlib import Path

import duckdb

from handles import HERE, WORDS, digest, lines, render

ADDRESS = HERE.parent / "research-address"
sys.path.insert(0, str(ADDRESS))
from select_files import EXCLUDE

LEDGER = "4be93e28dcc2fdd9b7d0b898700e0818b1d7170628e7ffa22b00b7e9cab6fff4"
TASKS = [
    "39d4791f12cf5ee2a2e56d47eeef559642a800534ff053e1ae3acab0a0c87067",
    "c50af8bffbfe70fc3a89b2e47825f299bc04c1058318fe2263b7e4857f8193d7",
]
OMIT = re.compile(
    r"\b(?:secret|private.key|ransom|trojan|illicit|shellcode|biolog\w*|plasmid|virolog\w*|bacteri\w*|sars|covid|bomb|explosiv\w*|weapon\w*|factorization|factoring|handshake|phage|antigen|viroid|offensive|mutation|microb\w*|antibod\w*|nuclease|sequence alignment|genomic\w*|genetically|protein|breach|scanning|vulnera\w*|injection|remote.code|escalat\w*|attack\w*|authorization|fingerprint\w*|abuse|keygen|private.token|keylogger)\b",
    re.IGNORECASE,
)
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?:.*)$")
SEED = "row-label-localization-20261226-1/"
LIMIT = 144


def key(s):
    return digest(SEED + s)


def deleted(path, source, patch):
    """Match exact paired paths and every old-side line, including hunk context."""
    old = lines(source)
    patch = patch.replace("\r\n", "\n").strip("\n") + "\n"
    parts = re.split(r"(?m)^diff --git ", patch)
    expected = "a/" + path + " b/" + path
    matches = [part for part in parts[1:] if part.partition("\n")[0] == expected]
    if len(matches) != 1:
        return None
    diff = lines(matches[0])
    starts = [i for i, v in enumerate(diff) if v.startswith("@@ ")]
    if not starts:
        raise ValueError("No hunks")
    meta = diff[: starts[0]]
    if "--- a/" + path not in meta or "+++ b/" + path not in meta:
        raise ValueError("Replacement required")
    edits = []
    last = 0
    for start, end in zip(starts, starts[1:] + [len(diff)], strict=True):
        h = HUNK.fullmatch(diff[start])
        if not h:
            raise ValueError("Hunk header")
        i, count, _, added = h.groups()
        cursor = int(i) - 1 if int(count or 1) else int(i)
        if not last <= cursor <= len(old):
            raise ValueError("Bad location")
        left = right = 0
        for v in diff[start + 1 : end]:
            if v == r"\ No newline at end of file":
                continue
            if not v or v[0] not in " +-":
                raise ValueError("Unexpected row")
            if v[0] in " -":
                if cursor >= len(old) or old[cursor] != v[1:]:
                    raise ValueError("Unverified source")
                if v.startswith("-") and old[cursor].strip():
                    edits.append(cursor + 1)
                cursor += 1
                left += 1
            if v[0] in " +":
                right += 1
        if (left, right) != (int(count or 1), int(added or 1)):
            raise ValueError("Incomplete hunk")
        last = cursor
    return edits


def load_inputs(root):
    ledger = (root / "matches-all.jsonl").read_bytes()
    assert sha256(ledger).hexdigest() == LEDGER
    records = [json.loads(v) for v in ledger.splitlines()]
    snapshots = json.loads(
        (HERE.parent / "research-toolrounds/snapshots.json").read_text()
    )
    files = [root / f"test-{i:05d}-of-00002.parquet" for i in (0, 1)]
    for f, h in zip(files, TASKS, strict=True):
        with f.open("rb") as b:
            assert file_digest(b, "sha256").hexdigest() == h
    with duckdb.connect() as con:
        joined = con.execute(
            "SELECT repo,instance_id,base_commit,problem_statement,patch FROM read_parquet(?)",
            [[str(f) for f in files]],
        )
        keep = {(r["repo"], r["issue"], r["base"]) for r in records}
        tasks = {}
        while found := joined.fetchmany(512):
            for repo, issue, base, task, patch in found:
                if (repo, issue, base) in keep:
                    assert issue not in tasks
                    tasks[issue] = (task, patch)
    return records, snapshots, tasks


def build(root, split, output=None):
    prior = json.loads((ADDRESS / "files.json").read_text())["files"]
    seen = {r["repo"].lower() for r in prior}
    seen_hash = {r["sha256"] for r in prior}
    records, snapshots, tasks = load_inputs(root)
    options = {}
    counts = Counter()
    chosen = []
    for r in sorted(records, key=lambda x: key(x["issue"])):
        if r["split"] != split:
            continue
        counts["all"] += 1
        repo = r["repo"].lower()
        path = r["path"]
        if not path.endswith(".py") or not re.fullmatch(r"[A-Za-z0-9_./+-]+", path):
            counts["filetype"] += 1
            continue
        if repo in seen or snapshots[r["key"]] in seen_hash:
            counts["earlier"] += 1
            continue
        statement, patch = tasks[r["issue"]]
        if not statement or not 50 <= len(statement.strip()) <= 5000:
            counts["question_size"] += 1
            continue
        source = (root / "source" / r["key"]).read_bytes()
        h = sha256(source).hexdigest()
        assert h == snapshots[r["key"]]
        s = source.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        if len(s) > 500000:
            counts["large_source"] += 1
            continue
        stimulus = f"{path}\n{repo}\n{s}\n{statement}"
        if EXCLUDE.search(stimulus) or OMIT.search(stimulus) or "\x00" in stimulus:
            counts["scope"] += 1
            continue
        try:
            edits = deleted(path, s, patch or "")
        except ValueError:
            counts["diff_mismatch"] += 1
            continue
        if not edits:
            counts["no_changes_here"] += 1
            continue
        view = render(path, s, "absolute")
        if len(view.addresses) > len(WORDS):
            counts["rows"] += 1
            continue
        gold = sorted(set(edits) & set(view.addresses))
        if not gold:
            counts["no_visible_change"] += 1
            continue
        counts["eligible"] += 1
        options.setdefault(repo, (r, statement.strip(), s, edits, gold, h))
    counts["repos"] = len(options)
    unique = set()
    for repo in sorted(options, key=key):
        r, issue, src, changed, gold, h = options[repo]
        if h in unique:
            continue
        unique.add(h)
        chosen.append((r, issue, src, changed, gold, h))
        if len(chosen) == LIMIT:
            break
    counts["sample"] = len(chosen)
    print(split, dict(counts))
    if not output:
        return
    output.mkdir(exist_ok=False, parents=True)
    public = []
    with (
        (output / "tasks.jsonl").open("x") as prompts,
        (output / "targets.jsonl").open("x") as targets,
    ):
        for r, question, s, changed, gold, h in chosen:
            k = r["key"]
            record = {
                name: r[name] for name in ("key", "issue", "repo", "base", "path")
            }
            task = {"key": k, "path": r["path"], "question": question, "source": s}
            result = {"key": k, "visible": gold, "changed": changed}
            print(json.dumps(task, separators=(",", ":")), file=prompts)
            print(json.dumps(result, separators=(",", ":")), file=targets)
            public.append(
                dict(
                    record,
                    sha256=h,
                    question_hash=digest(question),
                    source_hash=digest(s),
                    **{name: result[name] for name in ("visible", "changed")},
                )
            )
    manifest = {"counts": counts, "files": public}
    (output / "membership.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    build(
        Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) if len(sys.argv) > 3 else None
    )
