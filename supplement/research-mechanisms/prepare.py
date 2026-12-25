# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = ["duckdb==1.4.4", "tiktoken==0.14.0"]
# ///
"""Pin and join public benchmark inputs. Use a fresh temporary directory for DATA."""
import argparse
import concurrent.futures
import gzip
import hashlib
import json
import os
from pathlib import Path
import random
import re
import tarfile
import urllib.request

import duckdb
import tiktoken

HF = "https://huggingface.co/datasets/"
APPS = HF + "codeparrot/apps/resolve/0f10e424e13e1c2a69f851e153097b71b6734a1f/all/test/"
FILES = {
    "pack": (HF + "bigcode/humanevalpack/resolve/9a41762f73a8cb23bb5811b73d5aab164efcf378/python/test-00000-of-00001.parquet",
             "ed5f15d789156e21222bfcd556c425a39042355c84ae1e8b058abd6a3d7f8075"),
    "pred": (HF + "WhyDoYouCare/HumanEvalFixPredictions/resolve/7b3941e2196a1eaf97977e2584598db3d8f0ebb1/human_eval_fix.jsonl",
             "d7362d8c004ed1fc46ebcd18393018b166d2333045d302cf40ccb4272a63ac27"),
    "he-NoExtreme": ("https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus-NoExtreme.jsonl.gz",
                     "298f79977b2663b8b8ab6b5fa50b17d6f23a92603d24f39e26203fe58c37eeda"),
    "app0": (APPS + "0000.parquet", "f1c36415a9aabe114558a1b0a943f1dc50f2468f12c741585505f84ace577514"),
    "app1": (APPS + "0001.parquet", "3b02746c5f8ede88388a4635b8d38ab3a29b31f9f964d4758652bcec9dc85913"),
    "apps": ("https://media.githubusercontent.com/media/theoxo/self-repair/fcda7a193a732d89fc1f610074c719682228fbc4/paper/data/apps/apps-data.tar.bz2",
             "b134b32a4ab6b857e1d1b489504b4edbc6dc2e0f103007a44b6fed647a86cafc"),
}


def ensure(key):
    url, digest = FILES[key]
    path = data / key
    if not path.exists():
        part = path.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as resp, part.open("wb") as f:
            while chunk := resp.read(1 << 20):
                f.write(chunk)
        part.rename(path)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"Unexpected {key} checksum")


def tok(text):
    return len(enc.encode_ordinary(text))


def he():
    with gzip.open(data / "he-NoExtreme") as f:
        plus = {int(r["task_id"].split("/")[-1]): r for r in map(json.loads, f)}
    q = duckdb.read_parquet(str(data / "pack"))
    records = {i: {} for i in range(164)}
    for rec in map(json.loads, (data / "pred").open()):
        meta = rec["metadata"]
        if meta["language"] != "python" or "local_" in meta["preds_path"]:
            continue
        ident = int(meta["dataset_sample"].split("/")[-1])
        model = Path(meta["preds_path"]).name.removesuffix(".jsonl")
        records[ident][model] = (rec["source"], rec["prediction"], bool(rec["passes_tests"]))
    for values in q.fetchall():
        r = dict(zip(q.columns, values))
        i = int(r["task_id"].split("/")[-1])
        name = r["entry_point"]
        assert plus[i]["entry_point"] == name
        source = r["declaration"] + r["buggy_solution"]
        examples = r["example_test"]
        # #119 contains two stray indented fragments before the actual test.
        if i == 119:
            examples = examples[examples.index("\ndef check(match_parens):") + 1:]
        if examples:
            assert examples.startswith("def check(") and examples.strip().endswith(f"check({name})")
        predictions = {}
        for model, (orig, text, verdict) in sorted(records[i].items()):
            assert source.strip() == orig.strip()
            predictions[model] = {"code": text, "out": tok(text), "original": verdict}
        assert len(predictions) == 15
        yield dict(id=i, entry=name, source=source, examples=examples, predictions=predictions,
                   prompt=tok(source + "\n" + r["instruction"]), kind=r["bug_type"],
                   tests=r["test"], oracle=plus[i]["prompt"] + plus[i]["canonical_solution"],
                   base=plus[i]["base_input"], extra=plus[i]["plus_input"], atol=plus[i]["atol"])


def apps_samples():
    # Fixed random positions. The source generator appends completed jobs in
    # arrival order, so using the first answer alone would risk a speed bias.
    with tarfile.open(data / "apps", "r|bz2") as arc:
        for member in arc:
            if member.name != "all-gpt4-repair-results-tokens.jsonl":
                continue
            for row in map(json.loads, arc.extractfile(member)):
                i = int(row["prob_path"].split("/")[-1])
                assert len(row["completions"]) == 50
                positions = random.Random(20261225 + i).sample(range(50), 10)
                samples = []
                for j, k in zip(positions[:5], positions[5:]):
                    a, b = (row["completions"][pos] for pos in (j, k))
                    c = None
                    # Only use a saved feedback repair if its trigger was one
                    # of the exposed examples. Otherwise use the fresh draw.
                    first = next((h for h, v in enumerate(a["errors"]) if v != "passed"), None)
                    if first is not None and first < 3 and a["repairs"]:
                        c = a["repairs"][0]
                    def payload(v, key="executed_completion"):
                        return dict(code=v[key] or "", out=v["tokens_generated"], original=bool(v["binary"]))
                    samples.append(dict(index=j, a=payload(a), b=payload(b),
                                        c=payload(c, "repaired_program") if c else None))
                yield i, samples
            return
    raise ValueError("Missing GPT-4 ledger")


def apps():
    ledger = dict(apps_samples())
    assert len(ledger) == 300
    # Short, ordinary stdin/stdout exercises. No execution of the dataset's
    # reference implementations; those columns are never read.
    omit = re.compile(r"\b(cryptogr\w*|hashing|cryptosystem|decryption|encryption|exploits?|malicious|"
                      r"private key|sha[-0-9]+|rsa|phishing|decrypt|encrypt|hacking)\b", re.I)
    excluded = {}
    q = duckdb.read_parquet([str(data / f"app{n}") for n in (0, 1)])
    rows = q.filter("problem_id in (" + ",".join(map(str, ledger)) + ")").project(
        "problem_id, question, input_output, difficulty").order("problem_id").fetchall()
    assert len(rows) == 300
    for i, question, raw, difficulty in rows:
        io = json.loads(raw)
        pairs = list(zip(io["inputs"], io["outputs"], strict=True))
        def small(x, y):
            return isinstance(x, str) and isinstance(y, str) and len(x) + len(y) <= 4096
        if omit.search(question):
            excluded[i] = "out-of-scope"
        elif "fn_name" in io:
            excluded[i] = "non-stdio"
        elif not all(small(x, y) for x, y in pairs[:3]):
            excluded[i] = "large-prefix"
        else:
            seen = {tuple(x.split()) for x, _ in pairs[:3]}
            blind = []
            for x, y in pairs[3:]:
                if small(x, y) and tuple(x.split()) not in seen:
                    blind.append((x, y))
                    seen.add(tuple(x.split()))
            if len(seen) < 6 or len(blind) < 3:
                excluded[i] = "few-distinct"
                continue
            yield dict(id=i, kind=difficulty, prompt=tok(question), samples=ledger[i],
                       examples=pairs[:3], tests=blind)
    from collections import Counter
    print("APPS exclusions", dict(Counter(excluded.values())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("suite", choices=("he", "apps"))
    args = parser.parse_args()
    data = args.directory.resolve()
    data.mkdir(exist_ok=True)
    os.environ["TIKTOKEN_CACHE_DIR"] = str(data / "tiktoken")
    enc = tiktoken.get_encoding("o200k_base")
    keys = ("pack", "pred", "he-NoExtreme") if args.suite == "he" else ("apps", "app0", "app1")
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(ensure, keys))
    rows = list(he() if args.suite == "he" else apps())
    if args.suite == "he":
        models = {key.split(".run_")[0] for key in rows[0]["predictions"]}
        print("Identical triplets:", {
            m: sum(len({r["predictions"][f"{m}.run_{j}"]["code"] for j in range(3)}) == 1
                   for r in rows) for m in sorted(models)})
    with (data / (args.suite + ".jsonl")).open("w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(args.suite, len(rows))
