# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken==0.14.0"]
# ///
"""Rebuild the public, numeric workload. No model calls or subscriptions.

IronBee (MIT; see NOTICE) reviewed whole PRs, not file shards. Its review + judge
tables are the only source of model outcomes. Reconstruct a *possible* set of
file-shard prompts on the same benchmark forks, retaining only length metadata.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha1
from io import StringIO
import json
from pathlib import Path
import re
import sys
from time import sleep
from urllib.parse import quote
from urllib.request import urlopen

import tiktoken

ROOT = Path(__file__).resolve().parent
PIN = "d7300e86b568dad527f501f50510ab5bdbff3bb5"
URL = f"https://raw.githubusercontent.com/ironbee-ai/code-review-benchmarks/{PIN}/"
MODELS = {"gpt-6.1-sol": "sol", "claude-sonnet-5.5": "sonnet", "gemini-4-argon": "argon"}
ENC = tiktoken.get_encoding("o200k_base")
WORD = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]{4,}")
BINARY = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".webp", ".woff", ".woff2",
          ".ttf", ".pdf", ".zip", ".gz", ".jar", ".class", ".so", ".dylib", ".exe",
          ".bin", ".lock", ".snap", ".mp4", ".webm", ".mp3")


def fetch(url):
    for i in range(4):
        try:
            with urlopen(url, timeout=40) as r:
                return r.read()
        except OSError:
            if i == 3:
                raise
            sleep(2**i)


def table(name):
    data = fetch(URL + "results/dataset/" + name + ".csv").decode()
    return list(csv.DictReader(StringIO(data)))


def records():
    # Data here cover the entire PR, including billed retries. None are file calls.
    with ThreadPoolExecutor(4) as pool:
        prs, runs, calls, gold, outcomes, findings = pool.map(
            table, ["prs", "runs", "calls", "goldens", "golden_results", "findings"])
    core = {r["golden"] for r in gold if r["in_core"] == "True"}
    n = Counter(x.split("#")[0] for x in core)
    ttfb = {r["run"]: float(r["first_chunk_s"] or 0) for r in calls if r["call"] == "0"}
    tp = defaultdict(list)
    fp = Counter()
    visible = defaultdict(Counter)
    for row in outcomes:
        if row["golden"] in core and row["found"] == "True":
            tp[row["run"]].append(int(row["golden"].split("#g")[1]))
    for row in findings:
        rid = row["run"]
        fp[rid] += int(row["panel"] == "false_positive")
        visible[rid][row["file"]] += int(row["chars"])
    review = defaultdict(lambda: defaultdict(list))
    for row in runs:
        if row["model"] not in MODELS:
            continue
        rid = row["run"]
        assert row["status"] == "ok"
        record = [int(row[k] or 0) for k in ("prompt_tokens", "output", "reasoning", "calls")]
        record += [float(row["latency_s"]), ttfb[rid], sorted(tp[rid]), fp[rid],
                   float(row["cost_uncached"]), visible[rid]]
        panel = review[row["pr"]][MODELS[row["model"]] + "-" + row["tier"]]
        assert len(panel) + 1 == int(row["repeat"])
        panel.append(record)
    assert len(review) == 50 and sum(n.values()) == 158
    return {r["pr"]: (int(r["changed_files"]), n[r["pr"]], review[r["pr"]]) for r in prs}


def length(text):
    return len(ENC.encode_ordinary(text))


def inputs(base, part):
    path = part.splitlines()[0].split(" b/", 1)[1]
    diff = ("diff --git " + part)[:40000]
    changes = "\n".join(line[1:] for line in diff.splitlines() if line[:1] in ("+", "-")
                        and not line.startswith(("+++", "---")))
    source = ""
    if not re.search(r"(?m)^deleted file mode|^[-+]Subproject commit ", part) and not path.lower().endswith(BINARY):
        content = fetch(base + quote(path))
        oid = re.search(r"(?m)^index [a-f0-9]+\.\.([a-f0-9]+)", part)
        if oid:
            assert sha1(b"blob %d\0" % len(content) + content).hexdigest().startswith(oid[1]), path
        source = content.decode(errors="replace")
    return path, length(diff) + 16, set(WORD.findall(changes)), source


def workload(meta, counts, pool):
    pr, url = meta["id"], meta["fork_pr_url"]
    files, n, reviews = counts[pr]
    diff = fetch(url + ".diff").decode(errors="replace")
    base = url.replace("github.com", "raw.githubusercontent.com").replace("/pull/", "/refs/pull/") + "/head/"
    paths, diffs, words, sources = zip(*pool.map(
        lambda part: inputs(base, part), re.split(r"(?m)^diff --git ", diff)[1:]))
    assert len(paths) == files and len(set(paths)) == len(paths), (pr, files, len(paths))
    # Same full-file character cutoffs as IronBee; our tokenization, framing and
    # diff lengths are proxies. Neighbours are *other changed files* only.
    remaining, sizes = 500000, [0] * files
    for i in sorted(range(files), key=lambda j: len(sources[j])):
        s = sources[i]
        if 0 < len(s) <= min(60000, remaining):
            remaining -= len(s)
            lines = s.split("\n")
            width = len(str(len(lines)))
            block = "\n".join(f"{k:>{width}} | {v}" for k, v in enumerate(lines, 1))
            sizes[i] = length(paths[i]) + 8 + length(block)
    keys = [set(WORD.findall(s)) if sizes[i] else set() for i, s in enumerate(sources)]
    df = Counter(w for k in keys for w in k)
    near = []
    for i, query in enumerate(words):
        hits = Counter()
        for j, bag in enumerate(keys):
            if j != i:
                hits[j] = sum(1 / df[w] for w in sorted(query & bag) if df[w] <= 8)
        near.append([k for k in sorted(hits, key=lambda j: (-hits[j], sizes[j], j)) if hits[k] > 0][:4])
    for panel in reviews.values():
        for row in panel:
            chars = row[-1]
            # Sparse file-attributed visible character weights; -1 means unlocated.
            row[-1] = [[paths.index(p) if p in paths else -1, x] for p, x in chars.items()]
    return dict(pr=pr, core=n, sizes=sizes, diffs=diffs, near=near, reviews=reviews)


if __name__ == "__main__":
    tasks = json.loads(fetch(URL + "data/sets/full.json"))
    counts = records()
    out = ROOT / "reviews.jsonl"
    resume = "--resume" in sys.argv
    done = [json.loads(x)["pr"] for x in out.read_text().splitlines()] if resume else []
    assert done == [m["id"] for m in tasks[:len(done)]]
    with ThreadPoolExecutor(5) as pool, out.open("a" if resume else "w") as f:
        for task in tasks[len(done):]:
            item = workload(task, counts, pool)
            print(json.dumps(item, separators=(",", ":")), file=f, flush=True)
            print(item["pr"], len(item["diffs"]), sum(item["sizes"]), flush=True)
