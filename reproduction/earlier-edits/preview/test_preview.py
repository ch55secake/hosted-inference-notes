"""Offline controls for section assembly, scheduling bounds and version notices."""

import json
import sys
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from extract import accept, candidates, extract, render
from host import Event, outcome, pool, triggers
from visibility import RULES, Label, contrast, policies

from example import GUIDE, RATE


def inputs():
    assert accept(b"x", b"x", True)
    assert not any(
        [
            accept(b"x", b"xx", True),
            accept(b"x", b"x", 1),
            accept(None, None, True),
            accept(b"", b"", True),
        ]
    )
    mixed = GUIDE + RATE
    assert render(extract("prologue\n" + mixed + "details\n")) == mixed
    for bad in (
        RATE[:-1],
        RATE.replace("-1 +1", "-2 +1"),
        RATE.replace("-1 +1", "-1 +2"),
        RATE.replace("+1 @@", "+1,2 @@"),
        RATE.replace("rates.py", "../rates.py"),
        RATE.replace("rates.py", ".git/rates.py"),
        GUIDE.replace("100644", "120000"),
        RATE + RATE,
        RATE + "\x00",
        RATE + "@@ -1 +1 @@\n",
        RATE + "diff --git ab\n",
        RATE + "detail\n" + GUIDE,
        "x" * 524289,
    ):
        assert not extract(bad)
    assert not any(extract(RATE[:n]) for n in range(len(RATE)))
    assert extract(RATE + "\\ No newline at end of file\n")
    removed = (
        GUIDE.replace("new file", "deleted file")
        .replace("--- /dev/null\n+++ b/guide.py", "--- a/guide.py\n+++ /dev/null")
        .replace("-0,0 +1", "-1 +0,0")
        .replace("+expect", "-expect")
    )
    assert extract(removed)[0].mode == "delete"

    def item(txt, **kw):
        return SimpleNamespace(
            **(
                dict(
                    passed=True, full=True, matched=True, command="git diff", result=txt
                )
                | kw
            )
        )

    for kw in (
        dict(passed=False),
        dict(full=False),
        dict(matched=False),
        dict(command="other"),
    ):
        assert not list(candidates([item(RATE, **kw)]))
    n = 0
    rev = RATE.replace("20", "21")
    for length in range(6):
        for displays in product([RATE, GUIDE, rev, ""], repeat=length):
            stream = list(candidates(item(t) for t in displays))
            opts = policies(stream)
            assert opts["first"] == opts["all"][:1] and opts["two"] == opts["all"][:2]
            by_name = {}
            offered = set()
            for j, record in enumerate(displays, 1):
                if not record:
                    continue
                by_name["g" if record == GUIDE else "r"] = record
                offered.add("".join(by_name[x] for x in sorted(by_name)))
            assert {b for _, b in opts["merged"]} == offered
            if mixed in offered:
                assert GUIDE in displays and RATE in displays
            for action in opts.values():
                z = contrast(action, Label(mixed, True, length + 1))
                assert z["units_1"] == z["lead"] <= z["hit"] <= z["fired"]
                assert z["units_1"] <= z["units_3"] <= z["units_10"] <= z["extra"]
            n += 1
    return n


def hosts():
    edit = Event("a", "b", True, False, 10, True)
    same = Event("b", "b", True, False, 40)
    check = replace(same, check=True)
    stop = replace(same, stop=True)
    what = [
        same,
        check,
        replace(same, review=True),
        edit,
        replace(same, end="c"),
        replace(same, ok=False),
        replace(same, start=None),
    ]
    assert outcome([edit, check, stop], 0) == ("stable", (80, 40, 1))
    assert outcome([edit, same], 0)[0] == "interrupt"
    assert outcome([edit, replace(same, end=None), stop], 0)[0] == "gap"
    assert outcome([edit, replace(same, end="z"), stop], 0)[0] == "reverted"
    assert outcome([edit, replace(stop, ms=None)], 0) == ("stable", None)
    assert not dict(triggers([replace(edit, ok=False), same, stop]))
    assert dict(triggers([edit] + [same] * 5 + [stop])) == dict(
        patch=0, one=1, two=2, three=3, five=5
    )
    n = 0
    for tail in product(what, repeat=4):
        run = (edit, *tail, stop)
        pairs = list(triggers(run))
        assert len(pairs) == len(dict(pairs))
        for j in range(len(run)):
            assert list(triggers(run[:j])) == [(a, i) for a, i in pairs if i < j]
        for name, i in pairs:
            q = run[i]
            assert name != "check" or q == check
            verdict, v = outcome(run, i)
            assert (verdict == "stable") == all(
                x.start == x.end == q.end for x in run[i + 1 :]
            )
            if v:
                assert v[0] == 40 * (len(run) - 1 - i)
        n += 1
    z = pool([(0, [[edit, check, stop], [edit, check]])])
    assert z["check"]["stable"] == 1 and z["check"]["interrupt"] == 1
    return n


def archive():
    checks = 0
    for fold in ("dev", "test"):
        region = json.loads((HERE / (fold + ".json")).read_bytes())
        for key, r in region.items():
            s = r["scope"]
            f = r["files"]
            assert s["attempts"] == s["known"] + sum(
                v for k, v in s.items() if k.startswith("skip_")
            )
            assert f["standard"] + f.get("unsupported", 0) == s["known"]
            assert (
                f["seen_new"] <= f["new_files"] <= f["files"]
                and f["seen"] <= f["files"]
            )
            assert (
                r["merged"]["hit"] - r["all"]["hit"]
                == s["merge_gain"] - s["merge_loss"]
            )
            for rule in RULES:
                c = Counter(r[rule])
                assert c["hit"] + c["miss"] == c["known"] == c["fired"] - c["unknown"]
                assert c["jobs"] == c["known_jobs"] + c["unknown_jobs"]
                assert (
                    c["at10"]
                    <= c["at3"]
                    <= c["lead"]
                    == c["units_1"]
                    <= c["hit"]
                    <= f["all_seen"]
                )
                assert c["pass_lead"] <= c["pass_hit"] == c["hit"] - c["fail_hit"]
                assert c["units_1"] <= c["units_3"] <= c["units_10"] <= c["extra"]
                assert c["units_3"] <= 3 * c["lead"] and c["units_10"] <= 10 * c["lead"]
                assert c["repos_hit"] <= c["issues_hit"] <= c["hit"]
                if key == "both":
                    for field, value in c.items():
                        if not field.startswith(("issues", "repos")):
                            assert value == sum(
                                region[m][rule].get(field, 0) for m in ("opus", "sol")
                            )
                checks += 1
    data = json.loads((HERE / "host.json").read_bytes())
    for entry in data.values():
        for r in entry.values():
            for key, c in r.items():
                if key == "scope":
                    continue
                assert sum(
                    c.get(x, 0)
                    for x in ("changed", "reverted", "gap", "interrupt", "stable")
                ) == c.get("notices", 0)
                assert c["ms"]["n"] <= c.get("stable", 0) <= c.get("reported", 0)
                assert (
                    c.get("prior_minute", 0)
                    <= c.get("prior_ten", 0)
                    <= c.get("ten", 0)
                    <= c["ms"]["n"]
                )
                if c["ms"]["n"]:
                    assert c["before"]["total"] <= c["ms"]["total"] <= r["scope"]["ms"]
                checks += 1
    return checks


if __name__ == "__main__":
    print(
        "Checked",
        inputs(),
        "observation sequences,",
        hosts(),
        "host sequences and",
        archive(),
        "aggregate policy cells.",
    )
