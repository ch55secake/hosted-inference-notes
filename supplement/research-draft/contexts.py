# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Prepare inert, clipped histories. No subsequent action or issue outcome used."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

from transitions import HERE, digest, event

sys.path.insert(0, str(HERE.parent / "research-handles"))

from inputs import connection, rows
from select_cases import OMIT, EXCLUDE

MORE = re.compile(
    r"(?i)\b(?:passw\w*|hacking|backdoor|auth\w*|token\s*[:=]|keygen|aes|des|sha\d*|md5|"
    r"reverse.shell|tls|exfiltrat\w*|cve|attack\w*|steal\w*|remote.code|rce|reconnaissance|"
    r"factoris\w*|factoriz\w*|discrete.log\w*|elliptic.curve\w*|prime.numbers?|key.exchange|"
    r"malicious|fuzz\w*|xss|sqli|bioinformatics|biohazard|disease\w*|molecular|gene\w*sequenc\w*|"
    r"override.instructions?|ignore.previous|chmod|rm\s+-|curl|wget|os\.system|exec|eval|subprocess|"
    r"private|private_key|api_key|proxy|network|requests\.(get|post)|sockets?|os\.environ)\b"
    r"|https?://|</?tool_(call|response)>|\x00"
)
SEED = "draft-check-20261226/"
N = {"dev": 24, "test": 192}


def prior():
    files = [
        "research-address/files.json",
        "research-handles/membership.json",
        "research-ranking/transfer.json",
    ]
    return {
        r["repo"].lower()
        for name in files
        for r in json.loads((HERE.parent / name).read_text())["files"]
    }


def build(root, split):
    chosen = {}
    exclude = prior()
    counts = Counter()
    with connection() as db:
        items = rows(
            db.execute(
                "select repo, instance_id, trajectory from read_parquet(?)",
                [str(root / (split + ".parquet"))],
            )
        )
        for repo, issue, messages in items:
            if repo.lower() in exclude:
                continue
            # The predicate reads only the creation and its result.
            for j in range(1, len(messages) - 1):
                args = event(messages[j - 1], messages[j])
                if args is None or messages[j + 1]["role"] != "assistant":
                    continue
                counts["triggers"] += 1
                content = (messages[j - 1].get("content") or "").strip()
                text = args["file_text"]
                if (
                    not 200 <= len(text) <= 3000
                    or len(content) > 800
                    or "print(" not in text
                ):
                    counts["size_or_print"] += 1
                    continue
                exposed = "\n".join((repo, content, args["path"], text))
                if (
                    EXCLUDE.search(exposed)
                    or OMIT.search(exposed)
                    or MORE.search(exposed)
                ):
                    counts["scope"] += 1
                    continue
                counts["eligible"] += 1
                key = digest(SEED + issue + "/" + str(j))
                packet = dict(key=key, path=args["path"], text=text, preamble=content)
                meta = dict(
                    key=key,
                    repo=digest(repo),
                    issue=digest(issue),
                    index=j,
                    content=digest(text),
                    preamble=digest(content),
                    path=digest(args["path"]),
                )
                current = chosen.get(repo.lower())
                if current is None or current[0] > key:
                    chosen[repo.lower()] = key, packet, meta
    counts["repositories"] = len(chosen)
    used = set()
    cohort = []
    for name in sorted(chosen, key=lambda r: digest(SEED + "pick/" + r)):
        _, packet, meta = chosen[name]
        if meta["content"] in used:
            continue
        used.add(meta["content"])
        cohort.append((packet, meta))
        if len(cohort) == N[split]:
            break
    assert len(cohort) == N[split]
    return cohort, counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    seen = set()
    manifest = {}
    for part in N:
        cohort, summary = build(a.root, part)
        current = {v["content"] for _, v in cohort}
        assert not seen & current
        seen |= current
        data = "".join(
            json.dumps(o, sort_keys=True, separators=(",", ":")) + "\n"
            for o, _ in cohort
        )
        with (a.out / f"{part}.jsonl").open("x") as f:
            f.write(data)
        manifest[part] = dict(
            counts=summary, sha=digest(data), items=[r for _, r in cohort]
        )
        print(part, summary, "chosen", len(cohort), flush=True)
    with (a.out / "contexts.json").open("x") as f:
        print(json.dumps(manifest, indent=2, sort_keys=True), file=f)
