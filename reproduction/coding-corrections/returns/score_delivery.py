"""Reconcile the build links, report counts, scheduled runs and passive observers."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from schedules import hosts, managed, schedules

ROOT = HERE.parent


def jobs(name):
    return [
        json.loads(v)
        for v in (ROOT / "results" / (name + ".jsonl")).read_bytes().splitlines()
    ]


def get(r, k):
    return r.get(k, 0)


def total(a, key):
    return sum(get(z, key) for z in a)


def field(data):
    for p, f in data["builds"].items():
        old = data["exposure"][p]
        end = data["reports"][p]
        extra = data["extended"][p]
        recheck = data["contrasts"][p]
        allchecks = f["join_async"]
        assert old["all"]["n"] == allchecks["n"] == end["checks"]["old"]
        assert old["all"]["cross"] == f["join_cross"]["n"]
        assert old["all"]["pass_exit"] == end["checks"]["old_pass"]
        assert old["scope"]["reports"] == end["reports"]["n"]
        assert old["all"]["n"] + end["checks"]["after"] == end["checks"]["n"]
        assert extra["within"] == allchecks
        assert extra.get("across", {}).get("n", 0) == end["checks"]["after"]
        assert end["reports"]["n"] == end["alone"]["n"] + end.get("with_job", {}).get(
            "n", 0
        )
        assert end["reports"]["continued"] <= end["reports"]["resumed"]
        assert (
            recheck["next"]["base"]
            == end["checks"]["old_pass_cross"]
            == f["join_cross_zero"]["n"]
        )
        assert (
            get(recheck["next"], "fail")
            <= get(recheck["next"], "n")
            <= get(recheck["command"], "n")
        )
        for group, r in f.items():
            if not group.startswith("join_"):
                continue
            name = group.removeprefix("join_")
            assert (
                get(r, "confirmed")
                <= get(r, "linked")
                <= get(r, "status")
                <= get(r, "primary")
                <= get(r, "direct")
                <= r["n"]
            )
            assert get(r, "primary") == get(r, "status") + get(r, "missing") + get(
                r, "disagreement"
            )
            assert get(r, "primary") == get(r, "unique") == get(r, "feasible")
            assert get(r, "reference") == get(r, "identical") + get(r, "conflict")
            for tier in ("linked", "confirmed"):
                s = f.get(tier + "_" + name, {})
                assert get(r, tier) == get(s, "n")
                if not s:
                    continue
                assert (
                    s["over_30s"]
                    <= s["over_5s"]
                    <= s["over_1s"]
                    <= s["over_100ms"]
                    <= s["positive"]
                    <= s["n"]
                )
                assert s["ordered_decisions"] <= s["between"]
                if name == "foreground":
                    continue
                for key in (
                    "another",
                    "calls",
                    "another_token",
                    "token_calls",
                    "before_first",
                    "before_last",
                    "later_than_last",
                    "last_inside",
                    "last_message",
                    "last_token",
                    "last_tool",
                ):
                    values = [
                        s.get(key + "_" + m, 0) for m in ("0", "100", "1000", "2000")
                    ]
                    assert values == sorted(values, reverse=True)
                if not name.startswith("cross"):
                    continue
                for m in ("0", "100", "1000", "2000"):

                    def value(k):
                        return get(s, k + "_" + m)

                    assert value("before_first") <= value("before_last") <= s["ordered"]
                    assert (
                        value("before_last") + value("later_than_last") <= s["ordered"]
                    )
                    assert value("last_inside") + value("last_outside") <= value(
                        "before_last"
                    )
                    assert value("last_absolute") <= value("last_inside")
                    assert value("last_message") + value("last_in_flight") <= value(
                        "before_last"
                    )
        for tier in ("confirmed", "linked"):
            r = f[tier + "_async"]
            for ms in ("0", "100", "1000", "2000"):
                s = f.get("union_" + tier + "_all_" + ms, {})
                assert get(s, "n") <= r["calls_" + ms] and bool(s) == bool(
                    r["another_" + ms]
                )
    primary = data["builds"]["reserved"]
    assert [
        primary["join_async"][k] for k in "n direct primary linked confirmed".split()
    ] == [169, 159, 159, 154, 150]
    c = primary["confirmed_cross_zero"]
    assert [
        c[k]
        for k in "n before_first_1000 before_last_1000 last_in_flight_1000 last_token_1000 last_tool_1000 last_inside_1000 later_than_last_1000".split()
    ] == [61, 25, 36, 36, 3, 17, 26, 23]
    assert primary["union_confirmed_all_1000"]["ms"] == 48673
    assert [
        data["reports"]["reserved"]["reports"][k] for k in "n resumed continued".split()
    ] == [445, 5, 4]
    discord = data["contrasts"]["reserved"]["next_discord"]
    assert (
        discord["n"]
        == discord["confirmed"]
        == discord["partial"]
        == discord["missing_near_substring"]
        == 1
    )
    assert not any(discord.get(k, 0) for k in ("row", "coordinate", "removed"))


def signature(r):
    return r["block"], r["streamed"], r["action"], r["exit"], r["delay"]


def trials():
    cli, server, later, direct = map(jobs, ("stops", "server", "pending", "direct"))
    assert list(map(signature, cli)) == list(schedules()) and len(cli) == 42
    assert list(map(signature, server)) == list(managed()) and len(server) == 66
    common = [x for x in server if x["action"] not in ("memo", "late")]
    for a, b in zip(cli, common, strict=True):
        assert signature(a) == signature(b)
        for key in (
            "requests",
            "tools",
            "notice",
            "stops",
            "first_ok",
            "last_ok",
            "in_request",
        ):
            assert a[key] == b[key]
    for collection in (cli, server):
        for x in collection:
            act = x["action"]
            job = act != "plain"
            assert x["requests"] == (3 if not job else 5 if act == "late" else 4)
            assert x["tools"] == (
                4 if act in ("late", "memo") else 3 if act in ("edit", "read") else 2
            )
            assert x["stops"] == 1 + int(act == "report")
            assert x["first_ok"] == x["each_ok"] == (act != "report")
            assert x["marker"] and x["last_ok"] and x["gated_ok"]
            assert x["elapsed"] >= x["delay"] and x["wait_us"] > 0
            assert x["in_request"] == x["notice"] == x["new_assistant"] == int(job)
            assert not x["shown"] and x["before"] == 0
            assert (
                x["after_creation"]
                and x["first_token_early"] == x["streamed"]
                and x["before_token"] != x["streamed"]
            )
            assert x["in_store"] == 2 + int(x["streamed"]) + int(act == "late")
            assert x["reopened"] == (act == "report")
            assert x["order"] == x["after_response"] == job
            if collection is server:
                assert x["execution_ok"] and not x["ambiguous"]
                assert (
                    x["success"] == x["starts"] == 1 and x["idle"] == x["failed"] == 0
                )
                assert x["items"] == x["linked"] == x["delivered"] == int(job)
                assert x["server_stops"] == x["stops"] and x["step_ok"] == x["first_ok"]
                if job:
                    assert (
                        x["lead_us"] > 0
                        and x["bound_launch"]
                        and x["before_end"]
                        and x["before_send"]
                    )
                    assert x["prior_stop"] == (act == "report")
                    assert (
                        x["before_edit"] == x["mark_edit"] == (act in ("memo", "edit"))
                    )
                    assert x["after_edit"] == (act == "late")
                    if "edit_lead_us" in x:
                        assert x["before_edit"] == (x["edit_lead_us"] > 0)
    pattern = Counter(
        (ms, code, s)
        for ms in (150, 650, 2000)
        for code in (0, 1)
        for s in (False, True)
    )
    assert Counter((x["delay"], x["exit"], x["streamed"]) for x in later) == pattern
    for x in later:
        assert x["succeeded"] == x["starts"] == x["stops"] == x["tools"] == 2
        assert (
            x["requests"] == 4
            and x["later_requests"]
            == x["waits"]
            == x["notice"]
            == x["linked"]
            == x["enqueued"]
            == 1
        )
        assert (
            x["completed"]
            and x["ordered"]
            and x["marked"]
            and x["first_before_release"]
            and x["saw_verdict"]
        )
        assert (
            not x["release_after_exit"]
            and not x["continued_after_exit"]
            and not x["cli_before_release"]
        )
    for pending in (False, True):
        part = [x for x in direct if x["pending"] == pending]
        assert Counter((x["delay"], x["exit"], x["streamed"]) for x in part) == pattern
        for x in part:
            assert x["success"] == x["starts"] == 1 + int(pending)
            assert (
                x["tools"] == x["stops"] == 2
                and x["requests"] == 4
                and not x["timeout"]
            )
            assert (
                x["received"]
                == x["linked"]
                == x["notice"]
                == x["clean"]
                == x["enqueue"]
                == 1
            )
            assert x["failed"] == x["idle"] == 0 and x["last_ready"] and x["terminal"]
            assert x["first_pending"] == x["before_release"] == x["second"] == pending
            assert x["before_step_end"] == x["first_ready"] != pending
    return dict(cli=cli, managed=server, common=common, late=later, direct=direct)


def host_counts():
    data = jobs("host")
    assert [(r["block"], r["mode"], r["exit"], r["delay"]) for r in data] == list(
        hosts()
    )
    result = {}
    for name in ("pending", "foreground", "early", "native"):
        arm = [v for v in data if v["mode"] == name]
        assert len(arm) == 12 and total(arm, "exit") == 6
        job = name != "pending"
        queued = name in ("early", "native")
        for v in arm:
            assert v["host_exit"] == 0 and v["titles"] == 1 and not v["wrong"]
            assert v["submitted"] == (name != "foreground")
            assert v["submitted_before_release"] == (name in ("pending", "native"))
            assert v["release_before_exit"] == v["done_at_exit"] == v["returned"] == job
            assert v["shown"] == job and v["verdict"] == int(job)
            assert v["reported"] == 1 + int(queued) and v["requests"] == 3 + int(queued)
            assert v["delivered"] == v["notice"] == int(queued)
            assert v["waits"] == int(name == "native")
            assert (v["release_to_exit_us"] > 0) == v["release_before_exit"]
            assert v["armed_to_release_us"] >= (
                0 if name == "early" else v["delay"] * 1000
            )

        def triple(z):
            return [min(z), median(z), max(z)]

        result[name] = dict(
            n=len(arm),
            **{
                k: total(arm, k)
                for k in (
                    "titles",
                    "requests",
                    "shown",
                    "submitted",
                    "wrong",
                    "waits",
                    "done_at_exit",
                    "returned",
                    "delivered",
                    "notice",
                )
            },
            ready_us=triple(
                [v["armed_to_release_us"] + v["release_to_exit_us"] for v in arm]
            ),
            release_us=triple([v["release_to_exit_us"] for v in arm]),
        )
    return result


def summary():
    data = trials()
    result = {}
    for key, values in data.items():
        c = dict(
            n=len(values),
            requests=total(values, "requests"),
            tools=total(values, "tools"),
            stops=total(values, "stops"),
        )
        for k in (
            "first_ok",
            "last_ok",
            "success",
            "succeeded",
            "execution_ok",
            "step_ok",
            "mark_edit",
            "first_ready",
            "last_ready",
            "waits",
            "second",
            "linked",
        ):
            if k in values[0]:
                c[k] = total(values, k)
        for k in ("wait_us", "lead_us", "gap_us"):
            v = [r[k] for r in values if r.get(k) is not None]
            if v:
                c[k] = [min(v), median(v), max(v)]
        result[key] = c
    return result


if __name__ == "__main__":
    print(json.dumps(summary() | dict(host=host_counts()), indent=1, sort_keys=True))
