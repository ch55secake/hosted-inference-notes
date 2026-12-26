"""Terminal-Bench 4.1.0 public submissions and Harbor read-only client.

Uses an explicitly published project identifier. No login, local credentials,
model invocation, downloaded Python import or archived action is used.
"""

import hashlib
import json
import re
import time
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from http.client import IncompleteRead
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

HERE = Path(__file__).resolve().parent
SPLITS = HERE.parent / "research-frontier"
COMMIT = "567c989ec147751f955f5e29f6c2d57a51f636f2"
SDK_COMMIT = "459ff6ec99417589b7f679d14ddf3b3f0ae4f1dc"
GITHUB = f"https://raw.githubusercontent.com/harbor-framework/terminal-bench/{COMMIT}/leaderboard/submissions/"
CONSTANTS = f"https://raw.githubusercontent.com/harbor-framework/harbor/{SDK_COMMIT}/src/harbor/auth/constants.py"
CONSTANTS_SHA = "90cfcf350ecf396d9d6c6166faa6f54c9de4348deef6b6240440fdb942f71dd3"
PUBLIC = "https://ofhuhcpkvzjlejydnvyd.supabase.co"
LABEL_SHA = {
    "tasks": "c0c21632f0026f91319e80d38f76154685acd9f5fdcea20a9f439d6d7a238a93",
    "dev": "989a38f42eca3323a32ff048d4179a24c4ad871a54a01e1f6cad569eca656521",
    "test": "ece84f7dc1e86957835da9f2c4fd5e06a1d56cd47aa51af56f42e9363b61705f",
}
MODELS = {
    "claude-opus-5-6": (
        "2026-12-22-4-1-0-anthropic-claude-opus-5-6-max-claude-code.json",
        "501d44fd78b6231be9b8b51c860f7999de7017f5b5f89c490f5d4ee424f25549",
        "2415032e-4962-550f-8fb8-3ca5264efa13",
        "anthropic",
        "claude-code",
        "2.1.354",
    ),
    "claude-sonnet-5-6": (
        "2026-12-22-4-1-0-anthropic-claude-sonnet-5-6-max-claude-code.json",
        "28e349922a178b811860d3c272d8c3d68c2b5311859ea6c685477d218c9cc28a",
        "5559045d-9e34-59e4-b0cf-ef4825aa86b0",
        "anthropic",
        "claude-code",
        "2.1.354",
    ),
    "gpt-6.3-astra": (
        "2026-12-12-4-1-0-openai-gpt-6-3-astra-max-codex.json",
        "01704eb2dbbe504f033f6ae8eb3f32ca90a0881eef7b865cc3084269d702a196",
        "4b30c4e8-e97e-5c34-9e4f-05dfc27246f6",
        "openai",
        "codex",
        "0.177.1",
    ),
}

LOG = Lock()
LIMIT = 512 * 1024 * 1024
RETRY_DELAYS = (1, 2, 5, 10, 20)


def check(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False)


def lines(values):
    return "".join(encoded(v) + "\n" for v in values).encode()


def utc():
    return datetime.now(UTC).isoformat()


def write_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        check(path.read_bytes() == data, "existing artifact differs")
        return
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def log(path, event):
    with LOG, path.open("a") as f:
        print(encoded(event), file=f, flush=True)


def labels():
    parts = {}
    for name, want in LABEL_SHA.items():
        raw = (SPLITS / (name + ".txt")).read_bytes()
        check(digest(raw) == want, "split is different")
        rows = raw.decode().splitlines()
        check(len(rows) == len(set(rows)), "duplicate task")
        parts[name] = rows
    check(len(parts["dev"]) == 11 and len(parts["test"]) == 40, "task counts")
    check(
        set(parts["dev"]).isdisjoint(parts["test"])
        and set(parts["tasks"]) == set(parts["dev"] + parts["test"]),
        "split is not a partition",
    )
    return parts


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class ReadOnly:
    def __init__(self, root):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.key = None

    def get(self, url, tag, query=None):
        if url.startswith(PUBLIC + "/"):
            check(self.key, "missing public project identifier")
            headers = {"apikey": self.key}
        else:
            check(
                url == CONSTANTS or url in [GITHUB + c[0] for c in MODELS.values()],
                "unapproved source",
            )
            headers = {}
        if query is not None:
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
        payload = None if query is None else encoded(query).encode()
        for attempt in range(len(RETRY_DELAYS) + 1):
            start = utc()
            error = None
            count = 0
            try:
                req = Request(url, data=payload, headers=headers)
                with build_opener(NoRedirect()).open(req, timeout=90) as response:
                    check(response.status == 200, "unexpected status")
                    expected = response.headers.get("Content-Length")
                    if expected:
                        check(int(expected) <= LIMIT, "declared artifact too large")
                    data = response.read(LIMIT + 1)
                    count = len(data)
                    check(count <= LIMIT, "artifact too large")
                    if expected and count != int(expected):
                        raise OSError("truncated response")
                log(
                    self.root / "requests.jsonl",
                    {
                        "time": start,
                        "tag": tag,
                        "attempt": attempt + 1,
                        "status": 200,
                        "bytes": count,
                        "sha256": digest(data),
                    },
                )
                return data
            except HTTPError as exc:
                error = exc.code
                retry = exc.code in (408, 425, 429, 500, 502, 503, 504)
                delay = exc.headers.get("Retry-After")
                wait = int(delay) if delay and delay.isdigit() else 0
                exc.close()
            except (OSError, URLError, EOFError, IncompleteRead) as exc:
                error = type(exc).__name__
                retry = True
                wait = 0
            log(
                self.root / "requests.jsonl",
                {
                    "time": start,
                    "tag": tag,
                    "attempt": attempt + 1,
                    "status": error,
                    "bytes": count,
                },
            )
            if not retry or attempt == len(RETRY_DELAYS):
                raise RuntimeError(f"{tag} unavailable ({error})")
            time.sleep(max(wait, RETRY_DELAYS[attempt]))
        raise RuntimeError("request failed")

    def anonymous(self):
        # Read a single public literal as data from the pinned release. Never
        # import this file, consult the user's home directory, or send a login.
        src = self.get(CONSTANTS, "public-constants")
        check(digest(src) == CONSTANTS_SHA, "SDK changed")
        match = re.search(
            rb'^DEFAULT_SUPABASE_PUBLISHABLE_KEY = "(sb_publishable_[A-Za-z0-9_-]+)"',
            src,
            re.MULTILINE,
        )
        check(
            match is not None and PUBLIC.encode() in src,
            "public read configuration changed",
        )
        self.key = match[1].decode()
        return self

    def job(self, job):
        check(job in [v[2] for v in MODELS.values()], "unknown job")
        return self.get(
            PUBLIC + "/rest/v1/rpc/get_job_trials",
            "job/" + job,
            {
                "p_job_ids": [job],
                "p_page": 1,
                "p_page_size": 500,
                "p_attempts": "latest",
            },
        )

    def detail(self, tid):
        check(str(UUID(tid)) == tid, "invalid trial UUID")
        return self.get(
            PUBLIC + "/rest/v1/rpc/get_trial_detail",
            "detail/" + tid,
            {"p_trial_id": tid},
        )

    def trajectory(self, tid):
        check(str(UUID(tid)) == tid, "invalid trial UUID")
        return self.get(
            PUBLIC + "/storage/v1/object/results/trials/" + tid + "/trajectory.json",
            "atif/" + tid,
        )


def public_rows(root, client=None):
    """Join every published UUID before applying the fixed task eligibility list."""
    parts = labels()
    valid = set(parts["tasks"])
    summary = {}
    rows = []
    for model, (filename, expected, job, provider, agent, version) in MODELS.items():
        meta = root / filename
        if client and not meta.exists():
            write_once(meta, client.get(GITHUB + filename, "submission/" + model))
        content = meta.read_bytes()
        check(digest(content) == expected, "submission differs")
        entry = json.loads(content)
        check(
            entry["leaderboard"] == "4-1-0" and entry["source_jobs"] == [job],
            "job mismatch",
        )
        identity = entry["source_filter"]
        check(
            identity
            == {
                "agent": agent,
                "agent_version": version,
                "model_name": provider + "/" + model,
                "reasoning_effort": "max",
            },
            "source filter",
        )
        trials = entry["trials"]
        check(
            len(set(trials)) == len(trials) == 330 and not entry["disqualified_trials"],
            "selection mismatch",
        )
        raw = root / "jobs" / (job + ".json")
        if client and not raw.exists():
            write_once(raw, client.job(job))
        body = raw.read_bytes()
        hub = json.loads(body, parse_float=Decimal)
        check(
            hub["page"] == 1 and hub["total_pages"] == 1 and hub["total"] == 330,
            "pagination",
        )
        records = hub["items"]
        check(
            len(records) == 330 and {r["id"] for r in records} == set(trials),
            "trial lists differ",
        )
        by_task = Counter(x["task_name"] for x in records)
        check(
            len(by_task) == 66
            and set(by_task.values()) == {5}
            and valid <= by_task.keys(),
            "task cases",
        )
        for x in records:
            check(
                (
                    x["job_id"],
                    x["model_provider"],
                    x["model_name"],
                    x["agent_name"],
                    x["agent_version"],
                )
                == (job, provider, model, agent, version),
                "trial model or agent mismatch",
            )
            check(
                json.loads(x["config_values"]["agent.kwargs.reasoning_effort"])
                == "max",
                "effort",
            )
            check(str(UUID(x["id"])) == x["id"], "malformed identifier")
            check(
                re.fullmatch(
                    re.escape(x["task_name"].split("/")[1]) + r"__[A-Za-z0-9]{8}",
                    x["name"],
                ),
                "name mismatch",
            )
            if x["task_name"] not in valid:
                continue
            row = {
                k: x[k]
                for k in (
                    "id",
                    "job_id",
                    "task_name",
                    "model_provider",
                    "model_name",
                    "agent_name",
                    "agent_version",
                    "attempt",
                    "n_attempts",
                    "max_retries",
                    "retry_count",
                    "retry_index",
                    "started_at",
                    "finished_at",
                    "input_tokens",
                    "output_tokens",
                    "cache_tokens",
                    "cache_write_tokens",
                    "status",
                    "is_scored",
                    "reward",
                )
            }
            check(
                type(row["reward"]) is int and row["reward"] in (0, 1),
                "nonbinary reward",
            )
            price = x["cost_usd"]
            row["cost_usd_decimal"] = None if price is None else str(price)
            row["cost_usd"] = None if price is None else float(price)
            row["reasoning_effort"] = "max"
            row["submission_date"] = filename[:10]
            row["split"] = "dev" if x["task_name"] in parts["dev"] else "test"
            rows.append(row)
        summary[model] = {
            "repo_commit": COMMIT,
            "submission_url": GITHUB + filename,
            "submission_sha256": expected,
            "job": job,
            "job_url": "https://hub.harborframework.com/jobs/" + job,
            "model_id": provider + "/" + model,
            "agent": agent,
            "agent_version": version,
            "reasoning_effort": "max",
            "trials": len(trials),
            "github_ids_sha256": digest(lines(sorted(trials))),
            "hub_ids_sha256": digest(lines(sorted(x["id"] for x in records))),
            "github_only": 0,
            "hub_only": 0,
            "disqualified": 0,
            "source_tasks": len(by_task),
            "selected_tasks": len(valid),
            "selected_trials": 5 * len(valid),
            "dataset": "terminal-bench/terminal-bench@4.1.0",
        }
    check(len({x["id"] for x in rows}) == len(rows) == 765, "overlap or omitted trials")
    rank = {task: i for i, task in enumerate(parts["dev"] + parts["test"])}
    rows.sort(
        key=lambda x: (rank[x["task_name"]], digest(x["id"].encode()), x["model_name"])
    )
    counts = Counter()
    for r in rows:
        k = (r["model_name"], r["task_name"])
        r["trial_rank"] = counts[k]
        counts[k] += 1
    return rows, summary
