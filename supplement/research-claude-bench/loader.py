"""Strict, text-free loader and offline verifier for the public metadata ledgers."""

import argparse
import json
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from acquire import collect_metadata, paths
from audit import audit_metadata, reconcile
from census import records, summary
from sources import HERE, MODELS, check, digest, encoded, labels, lines, public_rows


def verify_files():
    digests = (HERE / "SHA256SUMS").read_text().splitlines()
    seen = set()
    for line in digests:
        sha, filename = line.split("  ", maxsplit=1)
        check(
            Path(filename).name == filename and filename not in seen,
            "invalid digest filename",
        )
        seen.add(filename)
        check(
            digest((HERE / filename).read_bytes()) == sha,
            "release differs: " + filename,
        )
    check(
        {
            "dev.jsonl",
            "test.jsonl",
            "dev-sessions.jsonl",
            "test-sessions.jsonl",
            "dev-details.jsonl",
            "test-details.jsonl",
        }
        <= seen,
        "incomplete pin list",
    )


def validate(row, detail, session, split):
    ident = row["id"]
    check(
        str(UUID(ident)) == ident and detail["id"] == session["id"] == ident,
        "foreign key",
    )
    check(row["split"] == split, "wrong split")
    _, _, job, provider, agent, version = MODELS[row["model_name"]]
    check(
        (row["job_id"], row["model_provider"], row["agent_name"], row["agent_version"])
        == (job, provider, agent, version),
        "job labels",
    )
    grade = detail.get("grade")
    check(
        detail["grade_equal"]
        == (grade == row["reward"] if grade is not None else None),
        "grade check",
    )
    check(
        detail["job_eval_equal"] == (detail["job_eval_reward"] == row["reward"]),
        "job eval check",
    )
    if session["class"] != 1:
        check(
            sum(x["n"] for x in session["by_model"]) == session["agent"]["n"],
            "model counts",
        )
        check(
            sum(x["n"] for x in session["by_model"] if not x["model_name"])
            == session["unnamed_steps"],
            "unnamed counts",
        )


@dataclass(frozen=True)
class Trial:
    job: dict
    detail: dict
    session: dict

    def trajectory(self, root: Path) -> dict:
        """Explicit opt-in to local inert JSON. Never execute or republish its contents."""
        check(self.session.get("class") != 1, "no pinned trajectory")
        validate(self.job, self.detail, self.session, self.job["split"])
        _, file = paths(Path(root), self.job)
        blob = file.read_bytes()
        check(
            len(blob) == self.session["bytes"]
            and digest(blob) == self.session["sha256"],
            "ATIF changed",
        )
        return json.loads(blob)


def ledger(name):
    return list(map(json.loads, (HERE / (name + ".jsonl")).read_bytes().splitlines()))


def trials(split="dev") -> Iterator[Trial]:
    check(split in ("dev", "test"), "unknown split")
    verify_files()
    fixed = labels()
    items = []
    for row, detail, session in zip(
        ledger(split),
        ledger(split + "-details"),
        ledger(split + "-sessions"),
        strict=True,
    ):
        validate(row, detail, session, split)
        items.append(Trial(row, detail, session))
    check(len({r.job["id"] for r in items}) == len(items), "duplicate UUID")
    design = Counter(
        (r.job["task_name"], r.job["model_name"], r.job["trial_rank"]) for r in items
    )
    expected = Counter(
        (label, model, i)
        for label in fixed[split]
        for model in MODELS
        for i in range(5)
    )
    check(design == expected, "changed design")
    yield from items


def verify_local(root, split, release):
    rows, submissions = public_rows(root)
    collect_metadata(rows, submissions)
    jobs, annotations = audit_metadata(root)
    check(
        jobs == json.loads((HERE / "job-comparison.json").read_bytes()),
        "job aggregates differ",
    )
    audited = list(
        map(json.loads, (root / (split + "-audit.jsonl")).read_bytes().splitlines())
    )
    combined = reconcile(root, split, [r.job for r in release], annotations, audited)
    check(
        lines(combined) == (HERE / (split + "-details.jsonl")).read_bytes(),
        "detail projection differs",
    )
    regenerated = list(records(root, split))
    check(
        lines(regenerated) == (HERE / (split + "-sessions.jsonl")).read_bytes(),
        "ATIF projection differs",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument(
        "--raw", type=Path, help="also regenerate from previously acquired local files"
    )
    args = parser.parse_args()
    ids = set()
    for split in ("dev", "test"):
        if args.split not in ("all", split):
            continue
        release = list(trials(split))
        check(ids.isdisjoint(t.job["id"] for t in release), "cross-split duplicate")
        ids.update(t.job["id"] for t in release)
        agg = summary(split, [r.session for r in release])
        check(
            (encoded(agg) + "\n").encode()
            == (HERE / (split + "-summary.json")).read_bytes(),
            "summary differs",
        )
        if args.raw:
            verify_local(args.raw, split, release)
        print(
            split,
            len(release),
            "trials verified",
            sum(t.session["class"] == 1 for t in release),
            "unavailable",
        )


if __name__ == "__main__":
    main()
