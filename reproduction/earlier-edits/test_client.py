"""Portable tests. These never start the actual compiler, client or server."""

import json
import sys
from pathlib import Path
from statistics import median

R = Path(__file__).resolve().parent
sys.path[:0] = [str(R), str(R / "client"), str(R / "core")]
from checker import Policy
from early import Argument, reduce
from fixture import (
    ALT,
    CONFIG,
    CONTRACT,
    DEFAULTS,
    NOTE,
    ORIGINAL,
    accepts,
    fixture,
    identity,
    preview,
)
from plan import summary
from schedule import Run, Window

from test_clock import step


def imitation(target, state):
    assert target == "fixture"
    return dict(version=identity(state), ok=accepts(state))


def stream():
    # At every split the same character stream must lead to the same job set.
    # Use a synchronous collector for fragmentation tests and the production
    # thread pool below to test waiting and invalidation.
    class Collect(Policy):
        def __init__(self):
            self.mode = "early"
            self.start = ORIGINAL.copy()
            self.reply = None
            self.buf = ""
            self.jobs = {}

        def launch(self, state, reason):
            self.jobs.setdefault(identity(state), reason)

    splits = 0
    conditions = 0
    for case in (
        "direct",
        "reverse",
        "dependent",
        "rescue",
        "diagnostic",
        "rejected",
        "drift",
    ):
        patch, a, b, final = fixture(case)
        assert json.loads(a + b) == dict(patchText=patch)
        assert preview(a[:-1]) is None
        assert (preview(a) is None) == (case == "reverse")
        assert (preview(a + b) is None) == (case == "rejected")
        early = Collect()
        for char in a + b:
            early.feed(char)
        for k in range(len(a + b) + 1):
            v = Collect()
            v.feed((a + b)[:k])
            v.feed((a + b)[k:])
            assert v.jobs == early.jobs and len(v.jobs) == 1 + (
                case in ("dependent", "rescue")
            )
            splits += 1
        for mode in ("post", "final", "early"):
            q = Policy(mode, "fixture", imitation)
            try:
                q.feed(a)
                assert len(q.jobs) == int(mode == "early" and case != "reverse")
                q.feed(b)
                if case == "rejected":
                    assert not q.reply and q.accepted is None
                else:
                    body = q.on_apply(lambda: final)
                    assert body.endswith(identity(final))
                    assert q.accepted["ok"] == accepts(final)
                    assert q.accepted["version"] == identity(final)
                    assert ("TS2322" in body) != accepts(final)
                    try:
                        q.on_apply(lambda: final)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("duplicate report")
                conditions += 1
            finally:
                q.close()
    for data in [
        "",
        "{}",
        "[]",
        '{"patchText":true}',
        a[:-5],
        a.replace("prices.ts", "../prices.ts"),
        a.replace("prices.ts", "private.py"),
        a.replace("as const", "as const;"),
        a + "x" * 4096,
        (a + b)[:-1] + ',"extra":0}',
        a.replace("*** Update", "*** Delete"),
        a + "\x00",
    ]:
        assert preview(data) is None
    return dict(splits=splits, scenarios=conditions)


def stale():
    _, a, b, yes = fixture("direct")
    no = yes | {CONTRACT: ALT}
    assert identity(yes) != identity(no)
    assert identity(yes) == identity(yes | {NOTE: ORIGINAL[NOTE]})
    assert identity(yes) != identity(yes | {CONFIG: DEFAULTS})
    for values, expected in [
        ([yes, no, no, no], False),
        ([no, yes, yes, yes], True),
        ([yes, no, yes, no], None),
    ]:
        q = Policy("early", "fixture", imitation)
        events = iter(values)
        try:
            q.feed(a)
            q.feed(b)
            try:
                q.on_apply(lambda: next(events))
            except ValueError:
                assert expected is None and q.accepted is None and q.reply is None
            else:
                assert (
                    expected is not None
                    and q.accepted["ok"] == expected
                    and q.stale == 1
                )
        finally:
            q.close()
    # An unrecognised file state can never use a proposed verdict.
    q = Policy("early", "fixture", imitation)
    try:
        q.feed(a)
        try:
            q.on_apply(lambda: yes | {CONTRACT: "unrecognised data"})
        except ValueError:
            assert q.reply is None
        else:
            raise AssertionError("unrecognised input")
    finally:
        q.close()


def clocks():
    p = step("patch", same=False)
    v = step(
        "shell",
        narrow=("check",),
        foreground=1,
        window=Window(2, 12, (Run(1, 11, True),)),
    )
    a = Argument(2, 2, 10, 2)
    s = reduce([p, v], [a, None])
    assert (
        s["stable"]["ready"] == 3
        and s["stable"]["early"] == 9
        and s["stable"]["gain"] == 6
    )
    assert not reduce([p, v], [Argument(1, 2, 10, 1), None])["stable"]["pairs"]
    assert reduce([p, step("other"), v], [a, None, None])["wide"]["gain"] == 0
    assert (
        reduce([p, v], [Argument(2, None, None, 2), None])["stable"]["allowance"]
        == v.ms
    )


def recordings(folder=R / "outcomes"):
    deliveries = []
    for data, report in [("wire", "timing"), ("replication", "repeat_timing")]:
        rows = [
            json.loads(s)
            for s in (folder / (data + ".jsonl")).read_bytes().splitlines()
        ]
        z = summary(rows)
        assert z == json.loads((folder / (report + ".json")).read_bytes())
        assert z["scope"] == dict(
            sessions=210,
            requests=420,
            jobs=214,
            completed=204,
            refused=6,
            reports=204,
            passing=186,
            failing=18,
            discarded=10,
            superseded=8,
            produced=214,
        )
        by = {}
        for row in rows:
            patch, a, b, want = fixture(row["case"])
            if row["lib"] == "default":
                want[CONFIG] = DEFAULTS
            assert (row["first_bytes"], row["remaining_bytes"]) == (
                len(a.encode()),
                len(b.encode()),
            )
            assert row["expected"] == identity(want)
            if row["case"] != "rejected":
                assert row["used"] == row["expected"] and row["verdict"] is accepts(
                    want
                )
            key = (row["lib"], row["case"], row["gap_ms"], row["block"])
            assert row["mode"] not in by.setdefault(key, {})
            by[key][row["mode"]] = row
        assert len(by) == 70
        for label, m in z["cells"].items():
            pairs = [
                d
                for (lib, case, gap, _), d in by.items()
                if label == f"{lib}_{case}_{gap}"
            ]
            for k in ("interval_us", "process_us", "residue_us", "waiting_us"):
                a = [d["final"][k] for d in pairs]
                b = [d["early"][k] for d in pairs]
                dd = [u - v for u, v in zip(a, b, strict=True)]
                gain = m["gain"][k]
                assert gain["median"] == median(dd)
                assert gain["sum"] == sum(a) - sum(b) and gain["before"] == sum(a)
                assert gain["positive"] == sum(u > v for u, v in zip(a, b, strict=True))
                assert gain["ppm"] == round((sum(a) - sum(b)) * 10**6 / sum(a))
        deliveries.append(
            [
                tuple(
                    x[k]
                    for k in (
                        "block",
                        "order",
                        "mode",
                        "case",
                        "gap_ms",
                        "lib",
                        "used",
                        "diagnostic",
                        "verdict",
                        "status",
                        "requests",
                        "jobs",
                    )
                )
                for x in rows
            ]
        )
    assert deliveries[0] == deliveries[1]


def test():
    z = stream()
    stale()
    clocks()
    recordings()
    return z | dict(sessions=420)


if __name__ == "__main__":
    print(test())
