"""Second calculation of the main peer result from the same pinned archive.

Share the recorded action grammar and write screen. Reconstruct the old blocks
by line walking and test each candidate directly, without the first-hit index,
production diff parser or feature model. No action is executed.
"""

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataclasses import replace

from normalize import groups, process, user
from query import kind, probable
from roster import dataset, guard

H = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def target(row, t):
    text = row["model_patch"]
    if (
        row["resolved"] != 1
        or not text
        or t["evaluation"]["evaluation_matches_selected"] is not True
    ):
        return
    if t["normalization"]["model_patch_changed_by_redaction"] is not False:
        return
    if hashlib.sha256(text.encode()).hexdigest() != row["candidate_patch_sha256"]:
        return
    if re.search(
        r"^(?:new file |deleted file |rename |copy |Binary files|GIT binary patch)",
        text,
        flags=re.M,
    ):
        return
    files = []
    blocks = []
    old = None
    for s in text.split("\n"):
        if s.startswith("diff --git "):
            args = s.split()
            if len(args) != 4 or args[2][2:] != args[3][2:]:
                return
            files.append(args[2][2:])
            old = None
        elif s.startswith("@@ "):
            h = H.match(s)
            if not h:
                return
            old = []
            blocks.append((int(h.group(2) or 1), old))
        elif s and s[0] in " -" and old is not None:
            old.append(s[1:].rstrip("\r"))
    if not files or not 0 < len(blocks) <= 128:
        return
    if not all(n == len(v) and n > 0 for n, v in blocks):
        return
    return [
        re.compile(r"(?<![\w@.+-])" + re.escape(p) + r"(?![\w@.+/-])", re.ASCII)
        for p in files
    ], ["\n" + "\n".join(v) + "\n" for _, v in blocks]


def instant(want, obs):
    if not want:
        return None

    def at(pat, rows):
        return next(
            (k for k, (expr, one, two) in enumerate(rows) if pat.search(expr)), None
        )

    when = [at(x, obs) for x in want[0]]
    if None in when:
        return None
    for needle in want[1]:
        m = next(
            (k for k, (_, a, b) in enumerate(obs) if needle in a or needle in b), None
        )
        if m is None:
            return None
        when.append(m)
    return max(when)


def unit(s, x):
    raw = x.replace("\r\n", "\n")
    y = re.sub(r"^[\t ]{0,16}\d{1,9}[\t:-]", "", raw, flags=re.M | re.ASCII)
    return s + "\n" + x, "\n" + raw + "\n", "\n" + y + "\n"


def reduce(base):
    out = defaultdict(Counter)
    for panel in dataset(base, "test"):
        ts = process(panel)
        if not ts:
            continue
        proofs = {k: target(panel[k], t) for k, t in ts.items()}
        for k, t in ts.items():
            z = out[k[0]]
            z["targets"] += bool(proofs[k])
            seq = groups(t)
            if not seq:
                continue
            row = panel[k]
            v = t["evaluation"]["task_version"]
            if not row["initial_statement_matches_release"] or not v:
                continue
            peers = []
            for j, u in ts.items():
                if (
                    not proofs[j]
                    or j == k
                    or user(u) != user(t)
                    or not panel[j]["initial_statement_matches_release"]
                ):
                    continue
                if (
                    panel[j]["raw_trajectory_sha256"] == row["raw_trajectory_sha256"]
                    or u["evaluation"]["task_version"] != v
                ):
                    continue
                peers.append(j)
            if not peers:
                continue
            z["eligible"] += 1
            obs = [unit("", user(t))]
            locs = []
            for i, q in enumerate(seq[:-1], 1):
                if probable(q):
                    break
                if q.command:
                    q = replace(q, kind=kind(q.command))
                if q.lookup:
                    locs.append(i)
                obs.append(
                    unit(
                        q.command, q.result if q.passed and q.full and q.matched else ""
                    )
                )
            onset = {j: instant(proofs[j], obs) for j in peers}
            for variant, candidates in [
                ("primary", peers),
                (
                    "different",
                    [
                        j
                        for j in peers
                        if panel[j]["candidate_patch_sha256"]
                        != row["candidate_patch_sha256"]
                    ],
                ),
            ]:
                if not candidates:
                    continue
                z[variant + "_n"] += 1
                hits = [onset[j] for j in candidates if onset[j] != None]
                if not hits:
                    continue
                position = min(hits)
                left = max(0, len(locs) - max(1, sum(j <= position for j in locs)))
                after = max(0, sum(j >= position for j in locs) - 1)
                for name, value in [
                    ("complete", 1),
                    ("early", left > 0),
                    ("later", left),
                    ("alarm", after > 0),
                    ("gain", after),
                ]:
                    z[variant + "_" + name] += value
    return out


if __name__ == "__main__":
    guard()
    print(json.dumps(reduce(Path(sys.argv[1])), indent=1, sort_keys=True))
