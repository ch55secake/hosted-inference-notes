"""Offline archive, hostile ordering and recovery controls. Uses no live service."""

import itertools
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from frames import CASES, C, F, stimulus, wire
from observer import Hint
from results import report, review, signals

from transfer import aggregate, project


def archive():
    d = json.loads((ROOT / "decisions.json").read_bytes())
    ext = json.loads((ROOT / "extra.json").read_bytes())
    orig = json.loads((ROOT.parent / "preview/host.json").read_bytes())
    for k, v in d.items():
        assert v["all"]["count"] == orig[k]["strict"]["scope"]["calls"]
        assert v["all"]["report"] == orig[k]["strict"]["scope"]["reports"]
        assert (
            v["text"]["count"]
            == sum(v[x].get("count", 0) for x in ("phase", "comment"))
            + v["text"]["unknown"]
        )
        for rule in (
            "all",
            "text",
            "phase",
            "scan",
            "comment",
            "any",
            "patch_text",
            "patch_phase",
            "patch_scan",
        ):
            c = v[rule]
            assert c.get("report", 0) <= c.get("count", 0)
            if rule.startswith("patch"):
                assert (
                    c.get("current_stop", 0) <= c.get("stable", 0) <= c.get("count", 0)
                )
            for f in ("stream", "envelope"):
                u = c[f]
                if u["n"]:
                    assert (
                        0 <= u["p25"] <= u["p50"] <= u["p75"] <= u["max"] <= u["total"]
                    )
                    assert u["n"] <= c["report"]
        assert v["scan"]["report"] == v["all"]["report"] == v["scan"]["count"]
        assert v["patch_scan"].get("count", 0) == v["patch_scan"].get("current_stop", 0)
    counts = [0] * 7
    for k, v in ext.items():
        s = v["scope"]
        for rule in ("all", "text", "phase", "scan", "any"):
            c = v[rule]
            assert c["hit"] + c["miss"] == s["reports"]
            assert c["hit"] + c["false"] == c["predicted"] <= s["calls"]
            assert c["later_tool"] <= c["false"]
            if k in d:
                assert (c["hit"], c["predicted"]) == (
                    d[k][rule]["report"],
                    d[k][rule]["count"],
                )
        counts = [
            a + b
            for a, b in zip(
                counts,
                [
                    s["calls"],
                    s["reports"],
                    v["text"]["false"],
                    v["phase"]["miss"],
                    v["scan"]["false"],
                    v["scan"]["miss"],
                    s["sessions"],
                ],
                strict=True,
            )
        ]
    assert counts == [22746, 1051, 1495, 19, 1, 0, 112]
    assert ext["mixed"]["scan"]["later_tool"] == 0
    return counts


def projected():
    n = 0
    for size in range(6):
        for vals in itertools.product(("tool", F, C, "unknown"), repeat=size):
            ls = list(vals)
            direct = ls[: ls.index("tool")] if "tool" in ls else ls
            for ok, stop in itertools.product([True, False], repeat=2):
                label, tool, flags = project(dict(stop=stop, clean=ok, parts=ls))
                assert flags == (
                    True,
                    bool(direct),
                    direct[:1] == [F],
                    F in direct,
                    F in ls,
                )
                assert tool == ("tool" in ls)
                assert label == (ok and stop and not tool and len(ls) > 0)
                n += 1
    a = aggregate(
        [
            (
                "g",
                [
                    dict(stop=True, clean=True, parts=[C, F]),
                    dict(stop=False, clean=False, parts=[F]),
                    dict(stop=False, clean=True, parts=[C, "tool"]),
                ],
            )
        ]
    )
    assert (a["scan"]["false"], a["scan"]["hit"], a["phase"]["miss"]) == (1, 1, 1)
    return n


def scenarios():
    expected = dict(
        early=[(1, "preview")],
        late=[(3, "preview")],
        first_only=[(1, "preview")],
        promotion=[(3, "preview")],
        transition=[(1, "preview")],
        revision=[(1, "preview"), (3, "withdraw")],
        absent=[],
        comment=[],
        with_tool=[],
        false_end=[(1, "preview"), (4, "withdraw")],
    )
    n = 0
    for k in CASES:
        observed, closure = signals(k)
        assert observed == expected[k]
        assert (closure == "confirmed") == (len(observed) == 1)
        frames = stimulus(k, 1)
        seq = [e for stage in frames for e in stage]
        payload = b"".join(wire(f) for f in frames)
        assert [
            json.loads(z[6:]) for z in payload.splitlines() if z.startswith(b"data: ")
        ] == seq
        # Every incomplete prefix and every event deletion fails closed.
        for i in range(len(seq)):
            for variant in (
                seq[:i],
                seq[:i] + seq[i + 1 :],
                seq[:i] + [seq[i], seq[i]] + seq[i + 1 :],
            ):
                h = Hint()
                for e in variant:
                    h.feed(e)
                assert h.close(True) != "confirmed" and not h.active
                n += 1
        for clean in (False, None, 0, "ok", 1):
            h = Hint()
            for e in seq:
                h.feed(e)
            assert h.close(clean) != "confirmed" and not h.active
            assert h.close(True) is None
            n += 1
    seq = [e for stage in stimulus("early", 1) for e in stage]
    for name in (
        "response.failed",
        "response.incomplete",
        "response.cancelled",
        "error",
        "response.output_text.refusal",
    ):
        h = Hint()
        for e in seq[:-1]:
            h.feed(e)
        assert h.feed(dict(type=name, sequence_number=len(seq) - 1)) == "withdraw"
        assert not h.active and h.close(True) is None
        n += 1
    return n


def pending():
    rows = [
        json.loads(b) for b in (ROOT / "unfinished.jsonl").read_bytes().splitlines()
    ]
    assert len(rows) == 20 and sum(r["requests"] for r in rows) == 44
    for i, r in enumerate(rows):
        k = list(CASES)[i if i < 10 else 9 - i]
        assert k == r["kind"] and r["block"] == i // 10
        prev = [[30, 2]] if k == "transition" else []
        text = {F: 1, C: 2, None: 0}[CASES[k][1] or CASES[k][0]]
        assert text == r["stored"]
        last = prev + [[59, text]]
        added = [[5, 1]] if k in ("with_tool", "false_end") else []
        assert r["rows"] == [prev, [[0, 0]] + prev, [[0, 0]] + prev, last, added + last]


def measured():
    pending()
    path = ROOT / "calls.jsonl"
    assert report() == json.loads((ROOT / "results.json").read_bytes())
    vals = [json.loads(b) for b in path.read_bytes().splitlines()]
    for field, key in (
        ("paired", False),
        ("cli_phase", 1),
        ("points", []),
        ("stored", 2),
        ("requests", 1),
        ("tools", 2),
    ):
        changed = [vals[0] | {field: key}] + vals[1:]
        try:
            review(changed)
        except AssertionError:
            pass
        else:
            raise AssertionError(field)


def interfaces():
    def cli(*args):
        return subprocess.check_output([sys.executable, "-ISB", *args])

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "ordered records.jsonl"
        body = (
            (ROOT / "README.md")
            .read_text(encoding="utf-8")
            .split("```json\n", 1)[1]
            .split("```", 1)[0]
        )
        p.write_text(body, encoding="utf-8")
        job = "A=" + str(p)
        info = json.loads(cli(ROOT / "transfer.py", job))
        assert (
            info["scope"]["calls"] == 3
            and info["scan"]["false"] == 1
            and info["scan"]["hit"] == 1
        )
        assert (
            json.loads(cli(ROOT / "transfer.py", job, "B=" + str(p)))["scope"][
                "projects"
            ]
            == 2
        )
        p.write_bytes(cli(ROOT.parent / "example.py", "--jsonl"))
        h = ROOT.parent / "preview/host.py"
        obs = json.loads(cli(ROOT / "decisions.py", job))
        assert obs["all"]["count"] == json.loads(cli(h, job))["scope"]["calls"] == 4
        assert json.loads(cli(h, "--wide", job))["scope"]["calls"] == 4
        assert b"withdraw" in cli(ROOT / "demo.py")
        assert b"Only one" in cli(ROOT.parent / "preview/example.py")
        assert json.loads(cli(ROOT / "results.py", ROOT / "calls.jsonl")) == report()


if __name__ == "__main__":
    interfaces()
    observed = archive()
    count = projected()
    tests = scenarios()
    measured()
    print(
        "Checked",
        observed[0],
        "archived decisions in aggregate,",
        count,
        "phase projections,",
        tests,
        "event and closure controls, 33 client pairs and 20 unfinished-row controls.",
    )
