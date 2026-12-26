# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Cross-check intervals in other public harness archives without executing output."""

import json
import re
import sys
from collections import Counter
from pathlib import Path

from inputs import connection, rows

HERE = Path(__file__).resolve().parent
TOOL = "str_replace_editor"
TICK = chr(96)
PATTERN = re.compile(
    r"(?:OBSERVATION:|ERROR:)\nInvalid @view_range@(?: parameter)?: "
    r"\[(\d+), (\d+)\]\. Its second element @(\d+)@ should be smaller "
    r"than the number of lines in the file: @(\d+)@\.?".replace("@", TICK)
)
XML = re.compile(r"<function=str_replace_editor>(.*?)</function>\s*$", re.DOTALL)
PARAM = re.compile(r"<parameter=([a-z_]+)>(.*?)</parameter>", re.DOTALL)


def arguments(msg, xml):
    if msg["role"] != "assistant":
        return None
    if xml:
        content = msg["content"] or ""
        match = XML.search(content)
        if not match or content.count("<function=") != 1:
            return None
        pairs = PARAM.findall(match[1])
        if PARAM.sub("", match[1]).strip() or len(pairs) != len(dict(pairs)):
            return None
        args = {k: v.strip() for k, v in pairs}
        if "view_range" in args:
            try:
                args["view_range"] = json.loads(args["view_range"])
            except ValueError:
                return None
        prose = bool(content[: match.start()].strip())
    else:
        calls = msg["tool_calls"] or []
        if len(calls) != 1 or calls[0]["function"]["name"] != TOOL:
            return None
        try:
            args = json.loads(calls[0]["function"]["arguments"])
        except (TypeError, ValueError):
            return None
        prose = bool((msg.get("content") or "").strip())
    if (
        not isinstance(args, dict)
        or args.get("command") != "view"
        or not isinstance(args.get("path"), str)
        or set(args) - {"command", "path", "view_range"}
    ):
        return None
    return args, prose, bool((msg.get("reasoning_content") or "").strip())


def score(msgs, xml, swe):
    c = Counter(runs=1)
    tool = "user" if xml else "tool"
    for i, m in enumerate(msgs):
        if m["role"] == "assistant":
            c["assistant"] += 1
        if m["role"] != tool or i < 1:
            continue
        raw = (m["content"] or "").replace("\r\n", "\n").strip()
        match = PATTERN.fullmatch(raw)
        if not match:
            continue
        c["error_strings"] += 1
        first, end, echo, n = map(int, match.groups())
        parsed = arguments(msgs[i - 1], xml)
        if (
            not parsed
            or parsed[0].get("view_range") != [first, end]
            or not 1 <= first <= n < end
            or end != echo
        ):
            continue
        c["eligible"] += 1
        if i + 2 >= len(msgs) or msgs[i + 2]["role"] != tool:
            continue
        follow = arguments(msgs[i + 1], xml)
        if not follow or parsed[0]["path"] != follow[0]["path"]:
            continue
        c["same_file"] += 1
        if follow[0].get("view_range", [1, -1]) not in ([first, n], [first, -1]):
            continue
        c["interval"] += 1
        args, prose, thinking = follow
        c["interval_prose"] += int(prose)
        c["interval_reasoning"] += int(thinking)
        c["interval_neither"] += int(not (prose or thinking))
        output = (msgs[i + 2]["content"] or "").replace("\r\n", "\n")
        heading = "OBSERVATION:\n" if swe else ""
        heading += (
            "Here's the result of running "
            + TICK
            + "cat -n"
            + TICK
            + " on "
            + args["path"]
            + ":\n"
        )
        if not output.startswith(heading) or "<response clipped>" in output:
            continue
        body = output[len(heading) :].rstrip("\n").split("\n")
        if (
            not swe
            and "view_range" not in args
            and len(body) == n - first + 2
            and body[-1] == f"{n + 1:6}\t"
        ):
            body.pop()
        if len(body) != n - first + 1:
            continue
        strict = all(
            row.startswith(f"{index:6}\t") for index, row in enumerate(body, first)
        )
        if strict:
            c["number_verified"] += 1
            c["number_verified_neither"] += int(not (prose or thinking))
        # The XML archive strips terminal whitespace. Count a final bare
        # line number separately so that lost tabs never get byte credit.
        if strict or (
            xml
            and body[-1] == f"{n:6}"
            and all(
                row.startswith(f"{index:6}\t")
                for index, row in enumerate(body[:-1], first)
            )
        ):
            c["number_or_bare_final"] += 1
            c["number_or_bare_final_neither"] += int(not (prose or thinking))
    for key in ("eligible", "interval", "number_verified", "number_verified_neither"):
        c["runs_" + key] += int(c[key] > 0)
    return c


def smith(root):
    files = [str(root / f"train-{i:05d}-of-00008.parquet") for i in range(8)]
    with connection() as db:
        # Duplicate trajectory IDs exist. Break ties by shard and row number,
        # before touching any transcript, patch or verdict.
        db.execute(
            """
            create temporary table chosen as
            select filename, file_row_number, instance_id, traj_id
            from read_parquet(?, filename=true, file_row_number=true)
            where instance_id not in (select instance_id from read_parquet(?))
            qualify row_number() over (
                partition by instance_id
                order by sha256(traj_id), filename, file_row_number
            ) = 1
        """,
            [files[1:], files[0]],
        )
        assert db.execute("select count(*) from chosen").fetchone()[0] == 10356
        q = db.execute(
            """
            select dataset.messages
            from read_parquet(?, filename=true, file_row_number=true) dataset
            join chosen using(filename,file_row_number,instance_id,traj_id)
        """,
            [files[1:]],
        )
        total = Counter()
        for (messages,) in rows(q):
            total.update(score(messages, True, True))
    assert total["runs"] == 10356
    return total


def recent(root, name):
    path = str(root / f"{name}.parquet")
    with connection() as db:
        n, distinct, repos = db.execute(
            """
            select count(*), count(distinct instance_id), count(distinct repo)
            from read_parquet(?)
        """,
            [path],
        ).fetchone()
        assert n == distinct == 2500
        q = db.execute("select messages from read_parquet(?)", [path])
        total = Counter(repos=repos)
        for (messages,) in rows(q):
            total.update(score(messages, False, name == "sweagent"))
    assert total["runs"] == 2500
    return total


if __name__ == "__main__":
    root = Path(sys.argv[1])
    result = {"smith": smith(root)}
    if "--smith-only" not in sys.argv:
        for agent in ("openhands", "sweagent"):
            result["recent_" + agent] = recent(root, agent)
    print(json.dumps(result, indent=2))
    (HERE / "replication.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n"
    )
