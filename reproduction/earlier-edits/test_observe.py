"""Synthetic malformed and boundary cases for both observation adapters."""

import sys
from copy import deepcopy
from pathlib import Path

R = Path(__file__).resolve().parent
sys.path[:0] = [str(R), str(R / "terminal"), str(R / "core")]
from observe import command, observe, pool
from replay import classify, positions, project

from example import exercise, sample


def local():
    exercise()
    events = list(sample())

    def changed(j, k, v):
        a = deepcopy(events)
        a[j][k] = v
        return a

    def result(x):
        return pool([("one", x)])["field"]

    assert not result(events[:2] + [dict(kind="idle")] + events[2:])["native"]["n"]
    assert not result(changed(4, "linked", False))["stable"]["windows"]
    assert not result(changed(3, "linked", False))["stable"]["windows"]
    assert result(changed(3, "linked", False))["immediate"]["windows"] == 1
    assert not result(changed(3, "parts", []))["scope"]["patches"]
    assert not result(
        changed(2, "parts", events[2]["parts"] + [dict(type="text", text="comment")])
    )["native"]["n"]
    for k in ("error", "retry"):
        assert not result(changed(3, "message", events[3]["message"] | {k: True}))[
            "scope"
        ]["patches"]
    try:
        list(observe(changed(2, "linked", 1)))
    except ValueError:
        pass
    else:
        raise AssertionError
    for v in [
        None,
        "pytest | cat",
        "pytest; echo",
        "pytest\ntrue",
        "pytest $(pwd)",
        "echo",
        "git diff -- --check",
        "nova history logs 1",
    ]:
        assert command(v) != "check"
    assert command("nova --compact nix develop -c make check") == "check"
    assert command("git diff --cached --check") == "whitespace"
    for flag in ("created", "completed"):
        v = deepcopy(events)
        del v[4]["parts"][0]["time"][flag]
        z = result(v)
        assert z["all_checks"]["allowance"] == 900 and z["stable"]["unknown_ms"] == 900
    x = deepcopy(events)
    x[4]["parts"][0]["state"]["input"]["background"] = True
    assert not result(x)["scope"]["foreground"]
    x = deepcopy(events)
    x[4]["parts"][0]["state"]["metadata"]["exit"] = False
    assert not result(x)["scope"]["foreground"]
    x = deepcopy(events)
    x[3]["parts"][0]["state"]["metadata"]["files"][1]["file"] = "main.py"
    assert not pool([("one", x)])["input_clocks"]["scope"]["multi"]
    x[3]["parts"][0]["state"]["metadata"]["files"] = []
    assert pool([("one", x)])["input_clocks"]["scope"]["no_meta"] == 1


def public():
    def step(name="Read", args=None):
        return dict(
            source="agent",
            extra=dict(is_sidechain=False),
            metrics=dict(prompt_tokens=10, completion_tokens=5, cached_tokens=1),
            tool_calls=[
                dict(
                    tool_call_id="i",
                    function_name=name,
                    arguments=args or dict(file_path="lib/a.py"),
                )
            ],
            observation=dict(results=[dict(source_call_id="i", content="fixture")]),
        )

    v = step()
    assert classify(v, True, True)[0].lookup
    a = step("Bash", dict(command="cat x"))
    assert classify(a, True, True)[0].lookup
    b = step("exec_command", dict(cmd="cat x"))
    assert classify(b, True, False)[0].lookup
    for obs in [
        None,
        dict(results=[]),
        dict(results=[dict(source_call_id="i", content="")]),
        dict(results=[dict(source_call_id="b", content="x")]),
    ]:
        assert not classify(v | dict(observation=obs), True, True)[0].supported
    assert not classify(v | dict(tool_calls=v["tool_calls"] * 2), True, True)[
        0
    ].supported
    assert classify(step("Edit"), False, True)[1]
    assert (
        classify(
            step("Bash", dict(command='python -c \'open("file", "w").write("x")\'')),
            False,
            True,
        )[0].lookup
        is False
    )
    q, run = project([v, a, step("Edit"), v], True, "group", 1, 323456)
    assert q["edit_n"] == 1 and q["edit_out"] == 5 and run.marks["probable"] == 2
    assert run.usage["ms"] == 323 and run.usage["uncached"] == 36
    aside = v | dict(extra=dict(is_sidechain=True))
    assert positions([v, aside, a], True) == [0, 2]
    q, _ = project([v, aside, a, step("Edit"), v], True, "group", 0, 4000)
    assert not q["edit_n"] and q["n"] == 4


if __name__ == "__main__":
    local()
    public()
    print("Local and public observation boundary checks passed.")
