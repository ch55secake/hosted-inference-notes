"""Optional live experiment for a fixed TypeScript fixture and a loopback OpenCode profile."""

import json
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import f, inputs, shape
from compiler import check, compiler
from series import ARMS, SETTINGS, bench, plan


def emit(row):
    print(json.dumps(row, sort_keys=True, separators=(",", ":")), flush=True)


def same(a, b):
    assert all(a[k] == b[k] for k in ("version", "diagnostic", "ok"))


def service(tool):
    for form, lib, block, order in bench():
        shape(form)
        base = inputs(lib, 0)
        after = inputs(lib, 2)
        pre, seed = check(tool, base, prime=True)
        us = {}
        rows = {}
        for name in order:
            report, _ = check(
                tool, after, seed if name == "ready" else None, prime=name == "empty"
            )
            us[name] = report["end"] - report["begin"]
            rows[name] = report
        for x in rows.values():
            same(x, rows["fresh"])
        emit(
            dict(
                form=form,
                library=lib,
                block=block,
                order=order,
                us=us,
                seed_us=pre["end"] - pre["begin"],
                seed_bytes=len(seed),
                diagnostic=rows["fresh"]["diagnostic"],
            )
        )


def control(tool, form, lib):
    shape(form)
    fresh = {}
    for i in range(6):
        state = inputs(lib, i)
        answer, _ = check(tool, state)
        fresh[f.identity(state)] = answer
    base = inputs(lib)
    prime, seed = check(tool, base, prime=True)
    same(prime, fresh[f.identity(base)])
    return seed, fresh


def job(tool, state, *, info, expected):
    result, _ = check(tool, state, info)
    same(result, expected[result["version"]])
    return result


def clients(tool, smoke):
    import checker
    import wire
    from plan import one

    control_set = {key: control(tool, *key) for key in SETTINGS}

    def one_client(params):
        form, lib, case, gap, b, place, arm = params
        cache, mode = arm.split("_")
        seed, reference = control_set[form, lib]
        shape(form)
        wire.ALT = f.ALT
        # Everything else, including the input validator, is shared with study 85.
        fn = partial(job, info=seed if cache == "ready" else None, expected=reference)
        wire.Policy = partial(checker.Policy, fn=fn)
        x = wire.trial(tool, lib, case, gap, mode, b, place)
        one(x)
        assert all(
            q["diagnostic"] == reference[q["version"]]["diagnostic"] for q in x["trace"]
        )
        return x | dict(
            form=form, arm=arm, seed_bytes=len(seed) if cache == "ready" else 0
        )

    if smoke:
        for p in [
            ("global", "minimal", "direct", 100, 0, 0, "ready_final"),
            ("module", "default", "direct", 100, 0, 0, "ready_early"),
            ("module", "minimal", "rescue", 100, 0, 0, "ready_early"),
            ("module", "minimal", "drift", 100, 0, 0, "ready_final"),
            ("global", "minimal", "rejected", 100, 0, 0, "ready_early"),
        ]:
            emit(one_client(p))
        return
    for i, arm in enumerate(ARMS):
        one_client((*SETTINGS[(i + 1) % 4], "direct", 0, 0, i, arm))
    for i, p in enumerate(plan(), 1):
        emit(one_client(p))
        if i % 32 == 0 or i == 424:
            print("Completed", i, "client trials", file=sys.stderr, flush=True)


def main(task):
    with compiler("7.1.2") as tool:
        if task == "service":
            service(tool)
        elif task in ("smoke", "client"):
            clients(tool, task == "smoke")
        else:
            raise SystemExit("Choose service, smoke or client")


if __name__ == "__main__":
    main(sys.argv[1])
