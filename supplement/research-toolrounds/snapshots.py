# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Resolve first clipped whole-file views to pinned, passive public source snapshots."""

import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

from inputs import connection, rows

HERE = Path(__file__).resolve().parent
MAX_BYTES = 10 * 1024 * 1024
MANIFEST = HERE / "snapshots.json"
EDITOR = "str_replace_editor"
HEADER = "Here's the result of running " + chr(96) + "cat -n" + chr(96) + " on "


def read_args(messages, i):
    if i < 1 or i >= len(messages):
        return None
    before, msg = messages[i - 1 : i + 1]
    calls = before.get("tool_calls") or []
    if (
        before["role"] != "assistant"
        or len(calls) != 1
        or msg["role"] != "tool"
        or msg["name"] != EDITOR
        or msg["tool_call_id"] != calls[0]["id"]
        or calls[0]["function"]["name"] != EDITOR
    ):
        return None
    try:
        args = json.loads(calls[0]["function"]["arguments"])
    except (json.JSONDecodeError, TypeError):
        return None
    if (
        not isinstance(args, dict)
        or args.get("command") != "view"
        or not isinstance(args.get("path"), str)
        or set(args) - {"command", "path", "view_range"}
    ):
        return None
    return args


def first_view(messages):
    found = []
    for i, msg in enumerate(messages):
        if msg["role"] != "tool" or msg["name"] != EDITOR:
            continue
        output = msg["content"] or ""
        if not output.startswith(HEADER) or "<response clipped>" not in output:
            continue
        args = read_args(messages, i)
        if args and "view_range" not in args:
            found.append((i, args["path"]))
    return found


def source_url(repo, revision, requested):
    prefix = "/workspace/" + repo.replace("/", "__") + "__"
    if (
        not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repo)
        or not re.fullmatch("[0-9a-f]{40}", revision)
        or not requested.lower().startswith(prefix.lower())
    ):
        return None
    pieces = requested.split("/")[3:]
    if not pieces or any(p in ("", ".", "..") for p in pieces):
        return None
    rel = quote("/".join(pieces))
    return f"https://raw.githubusercontent.com/{repo}/{revision}/{rel}"


def snapshot_id(url):
    return hashlib.sha256(url.encode("ascii")).hexdigest()


def cases(root, split):
    tasks = [str(root / f"test-{i:05d}-of-00002.parquet") for i in range(2)]
    with connection() as db:
        q = db.execute(
            """
            select r.repo, r.instance_id, t.base_commit, r.trajectory
            from read_parquet(?) r left join read_parquet(?) t using(repo,instance_id)
        """,
            [str(root / f"{split}.parquet"), tasks],
        )
        for repo, issue, base, msgs in rows(q):
            found = first_view(msgs)
            url = source_url(repo, base, found[0][1]) if base and found else None
            yield repo, issue, msgs, found, url


def fetch(path, url, expected):
    if path.exists():
        data = path.read_bytes()
    else:
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=30) as inp:
                    data = inp.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    return "over-limit"
                path.write_bytes(data)
                break
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                code = getattr(error, "code", 0)
                if code in (400, 403, 404, 410, 451):
                    return f"HTTP-{code}"
                if attempt == 3:
                    return f"unavailable-{code}"
                time.sleep(2**attempt)
        time.sleep(0.25)
    digest = hashlib.sha256(data).hexdigest()
    if expected and digest != expected:
        raise ValueError(f"source digest differs from the original for {path.name}")
    return digest


def prepare(root):
    src = root / "source"
    src.mkdir(exist_ok=True)
    reuse = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else None
    jobs = {}
    for split in ("dev", "test"):
        for _, _, _, _, url in cases(root, split):
            if url:
                jobs[snapshot_id(url)] = url
    if reuse is not None:
        assert sorted(reuse) == sorted(jobs)

    def one(item):
        key, url = item
        expected = reuse.get(key) if reuse else None
        if expected and len(expected) != 64:
            return key, expected
        result = fetch(src / key, url, expected)
        if expected and result != expected:
            raise RuntimeError(f"Snapshot {key} unavailable ({result}).")
        return key, result

    results = {}
    print(f"Fetching or checking {len(jobs)} source snapshots", flush=True)
    with ThreadPoolExecutor(4) as pool:
        for i, (key, result) in enumerate(pool.map(one, sorted(jobs.items())), 1):
            results[key] = result
            if i % 200 == 0:
                print(f"  {i}/{len(jobs)}", flush=True)
    print(Counter("ready" if len(x) == 64 else x for x in results.values()))
    if reuse is None:
        MANIFEST.write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
