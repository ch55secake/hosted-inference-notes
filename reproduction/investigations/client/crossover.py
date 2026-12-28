"""Additional cost controls. Run in the same isolated macOS environment as experiment.py."""

from pathlib import Path
from unittest.mock import patch
import sys
import json

if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit("Use python3 -ISB")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import experiment as exp

probe = exp.probe
real_run = probe.run


def width_of(s):
    return len(probe.pack(s))


def cases():
    for m in range(2, 9):
        if m <= 5:
            edge = (1791 - 336 * m) // 2
            offsets = [("below", edge), ("above", edge + 1)]
        else:
            offsets = [("short", 0)]
        for label, amount in offsets:
            for chosen in (False, True):
                yield m, label, amount, chosen
        yield m, "mixed", None, True


def render(name, body):
    lines = body.splitlines()
    return f"Read file {name}, lines 1-{len(lines)}\n" + "\n".join(
        f"{i}: {s}" for i, s in enumerate(lines, 1)
    )


def fixture(m, amount, chosen):
    cases = [dict(key=f"k{i}", path=f"rate{(i + 1) % m}.py") for i in range(m)]
    first = m // 2
    active = cases[first]
    controls = dict(config="routing.txt", cases=cases)
    src = {"routing.txt": "route = " + active["key"] + "\n"}
    unused = 0
    special = cases[(first + 1) % m]
    for i, w in enumerate(cases):
        path = w["path"]
        value = f"RATE = {21 + 7 * i}\n"
        prefix = ""
        if w == active:
            if chosen:
                prefix = ('# selected "café" \\ files 0123456789\n') * 21
        elif amount is None:
            prefix = ('# case "café" \\ ' + "f" * i + "\n") * (i + 2)
        elif w == special and amount:
            prefix = "#" + "h" * (amount - 6) + "\n"
        src[path] = prefix + value
        if w != active:
            unused += width_of(render(path, src[path])) - width_of(render(path, value))
    assert amount is None or unused == amount
    return controls, src, unused


def invoke(mode, tree, controls):
    seen = []

    def capture(*args, **kwargs):
        if mode == "available":
            assert kwargs["custom"] is None
            kwargs["custom"] = exp.prepare
        requests, tools, files = real_run(*args, **kwargs)
        seen.extend(requests)
        return requests, tools, files

    method = "parallel" if mode == "available" else mode
    if mode == "available":
        # Keep single()'s check for the other methods. This one permits and requires
        # the additional definition while leaving all tool calls in the parallel form.
        path, after = exp.direct(controls, tree)
        options = controls["cases"]
        exp.probe.PROMPT = (
            exp.probe.PROMPT.split("\nMappings")[0]
            + "\nMappings\n"
            + "\n".join(c["key"] + " -> " + c["path"] for c in options)
        )
        front = [exp.native(exp.CONFIG), *[exp.native(c["path"]) for c in options]]
        observer = exp.Wire()
        req, tt, got = capture(
            [front, lambda doc: exp.answer(doc, options)],
            extension=False,
            files=tree,
            custom=None,
            observe=observer,
        )
        assert len(req) == len(observer.n) == 3 and all("read_case" in probe.tags(r) for r in req)
        assert all(t["state"]["status"] == "completed" for t in tt)
        assert len(tt) == len(tree) + 1 and got == after and tt[-1]["tool"] == "edit"
        result = (
            {"request_body": observer.n, "bytes": sum(observer.n)},
            exp.evidence(req[-2]),
            tt[-1]["state"]["input"],
            got,
        )
    else:
        with patch.object(probe, "run", capture):
            result = exp.single(method, tree, controls)
    return result, seen


def without_tool(req):
    tools = [t for t in req["tools"] if t["function"]["name"] != "read_case"]
    assert len(tools) == len(req["tools"]) - 1
    return dict(req, tools=tools)


def one(m, group, amount, chosen):
    request, src, unused = fixture(m, amount, chosen)
    values = {
        k: invoke(k, src, request) for k in ("serial", "parallel", "conditional", "available")
    }
    a, b, c, d = [v[0] for v in values.values()]
    assert a[2:] == b[2:] == c[2:] == d[2:]
    assert sorted(b[1]) == sorted(render(p, body) for p, body in src.items())
    assert b[1] == d[1] and all(t in b[1] for t in a[1]) and "\n\n".join(a[1]) == c[1][0]
    plain = values["parallel"][1]
    extra = values["available"][1]
    diff = [u - v for u, v in zip(d[0]["request_body"], b[0]["request_body"], strict=True)]
    same = [without_tool(s) == p for s, p in zip(extra, plain, strict=True)]
    return dict(
        width=m,
        group=group,
        long_active=chosen,
        unused=unused,
        predicted=1791 - 336 * m - 2 * unused,
        difference=c[0]["bytes"] - b[0]["bytes"],
        overhead=diff,
        equal_without_schema=same,
        by_mode={k: v[0][0]["request_body"] for k, v in values.items()},
    )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("Use no options for 29 cases or smoke for one.")
    for args in cases():
        print(json.dumps(one(*args), sort_keys=True), flush=True)
        if sys.argv[1:]:
            break
