"""Deterministic client fixture for paper 80. Requires the local controls of paper 69."""

from pathlib import Path
import hashlib, sys, os, json, shutil, re

HERE = Path(__file__).resolve().parent


def parent():
    root = HERE.parents[1] / "agent-actions/host"
    if not root.is_dir():
        root = HERE.parents[1] / "research-state/host"
    for name, digest in [
        ("probe.py", "32b034826f45c063dd73f3acefaa234a0662e4c1fa1475734b7b552368081ea5"),
        ("isolated.py", "1bd5f9059eea98c473620d16df94a0c234371f3926239e977f9e54a2a63f2787"),
        ("localhost.sb", "74cb200cf203698c8f4ecac6e0b00611edcb8d076f4a8a622aa658601ba9f1bc"),
    ]:
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError("control mismatch")
    return root


if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit("Use python3 -ISB")
sys.path.insert(0, str(parent()))
import probe

probe.TITLE = "Correct the configured workshop invoice rate"
probe.PROMPT = (
    "Read routing.txt to determine the active module. Its single line is route = KEY. "
    "Open the corresponding file and increment only its RATE constant by one. Leave "
    "all other files alone. Finish with a short report."
)
CONFIG = "routing.txt"


class Wire:
    def __init__(self):
        self.n = []

    def body(self, raw):
        self.n.append(len(raw))

    def watch(self, stdout, base, captured):
        captured.append(stdout.read())

    def finish(self, profile):
        pass

    def arrival(self):
        pass

    def usage(self, b, i):
        return b


def prepare(cfg, work, profile):
    a = profile / "plugin"
    a.mkdir()
    shutil.copyfile(HERE / "server.ts", a / "server.ts")
    cfg["plugins"] = [str(a)]


def fixture(width, selected, long):
    assert 2 <= width <= 8 and 0 <= selected < width
    choices = [
        dict(key="k" + str(j), path="rate" + str((3 * j + 1) % width) + ".py") for j in range(width)
    ]
    assert len({c["path"] for c in choices}) == width
    src = {CONFIG: "route = " + choices[selected]["key"] + "\n"}
    for j, c in enumerate(choices):
        note = "".join(
            "# Invoice line %02d in the standard workshop schedule of rate %02d\n" % (q, j)
            for q in range(96 if long else 0)
        )
        src[c["path"]] = note + "RATE = " + str(21 + 7 * j) + "\n"
    return src, dict(config=CONFIG, cases=choices)


def direct(inputs, authorized):
    # Ordinary one-process control over an approved dictionary, no client API.
    selector = authorized[inputs["config"]].strip("\n")
    values = [c["path"] for c in inputs["cases"] if selector == "route = " + c["key"]]
    (path,) = values
    old = authorized[path]
    prefix, number = old.rsplit(" = ", 1)
    after = authorized.copy()
    after[path] = prefix + " = " + str(int(number) + 1) + "\n"
    return path, after


def evidence(req):
    return [m["content"] for m in req["messages"] if m["role"] == "tool"]


def routing(doc, options):
    raw = "\n\n".join(evidence(doc))
    (key,) = re.findall(r"(?m)^1: route = (k[0-9])$", raw)
    (choice,) = [c["path"] for c in options if c["key"] == key]
    return choice


def native(p):
    return ("read", dict(path=p))


def answer(doc, options):
    name = routing(doc, options)
    body = "\n\n".join(evidence(doc))
    current = body.split("Read file " + name + ", lines ")[1].split("\n\n")[0]
    (v,) = re.findall(r"(?m)^\d+: RATE = (\d+)$", current)
    return [
        ("edit", dict(path=name, oldString="RATE = " + v, newString="RATE = " + str(int(v) + 1)))
    ]


def single(mode, src, request):
    options = request["cases"]
    probe.PROMPT = (
        probe.PROMPT.split("\nMappings")[0]
        + "\nMappings\n"
        + "\n".join(c["key"] + " -> " + c["path"] for c in options)
    )
    if mode == "serial":
        calls = [[native(CONFIG)], lambda doc: [native(routing(doc, options))]]
    elif mode == "parallel":
        calls = [[native(CONFIG), *[native(c["path"]) for c in options]]]
    else:
        assert mode == "conditional"
        calls = [[("read_case", request)]]
    path, expected = direct(request, src)
    w = Wire()
    rr, tt, after = probe.run(
        [*calls, lambda doc: answer(doc, options)],
        extension=False,
        files=src,
        custom=prepare if mode == "conditional" else None,
        observe=w,
    )
    assert len(rr) == len(w.n) == len(calls) + 2
    assert ("read_case" in probe.tags(rr[0])) == (mode == "conditional")
    assert all(t["state"]["status"] == "completed" for t in tt), (
        mode,
        probe.tags(rr[0]),
        [(t["tool"], t["state"].get("error", "")[:160]) for t in tt],
    )
    assert tt[-1]["tool"] == "edit" and after == expected and src != expected
    displays = evidence(rr[-2])
    assert len(displays) == (2 if mode == "serial" else 1 if mode == "conditional" else len(src))
    assert len(tt) == len(displays) + 1
    raw = "\n\n".join(displays)
    for p, body in src.items():
        visible = mode == "parallel" or p in (path, CONFIG)
        assert ("Read file " + p + "," in raw) == visible
        if visible:
            assert all(f"{i}: " + q in raw for i, q in enumerate(body.splitlines(), 1))
    o = dict(
        requests=len(rr),
        calls=len(tt),
        bytes=sum(w.n),
        request_body=w.n,
        results=sum(len(t.encode()) for t in displays),
        patch_bytes=len(probe.pack(tt[-1]["state"]["input"])),
    )
    return o, displays, tt[-1]["state"]["input"], after


def group(width, i, long):
    src, plan = fixture(width, i, long)
    vals = {name: single(name, src, plan) for name in ("serial", "parallel", "conditional")}
    a = vals["serial"]
    b = vals["parallel"]
    c = vals["conditional"]
    assert a[2:] == b[2:] == c[2:]
    assert all(t in b[1] for t in a[1])
    assert "\n\n".join(a[1]) == c[1][0]
    return dict(
        width=width, index=i, padding=96 if long else 0, **{k: v[0] for k, v in vals.items()}
    )


def negative():
    out = {}
    for case in (
        "denied",
        "denied_config",
        "bad_route",
        "multiline",
        "same_key",
        "same_file",
        "missing",
        "out_of_bounds",
        "out_of_tree",
        "unavailable",
        "redirect",
        "extra_member",
    ):
        w, i = (8, 2)
        src, q = fixture(w, i, False)
        src["private.py"] = probe.SENTINEL + "\n"
        opts = q["cases"]
        if case == "denied":
            opts[i]["path"] = "private.py"
        if case == "denied_config":
            q["config"] = "private.py"
        if case == "bad_route":
            src[CONFIG] = "route = k9\n"
        if case == "multiline":
            src[CONFIG] += "route = k3\n"
        if case == "same_key":
            opts[0]["key"] = opts[i]["key"]
        if case == "same_file":
            opts[0]["path"] = opts[i]["path"]
        if case == "missing":
            q["config"] = "missing.txt"
        if case == "out_of_bounds":
            opts.append(dict(key="k8", path="example.py"))
        if case == "out_of_tree":
            opts[i]["path"] = "../off.py"
        if case == "unavailable":
            opts[i]["path"] = "missing.py"
        if case == "redirect":
            src[CONFIG] = "route = private.py\n"
        if case == "extra_member":
            q["extra"] = "anything"
        rr, tools, final = probe.run(
            [[("read_case", q)]], extension=False, files=src, custom=prepare
        )
        assert len(rr) == 2 and len(tools) == 1 and final == src
        if case == "extra_member":
            status = tools[0]["state"]["status"]
            if status == "completed":
                assert "extra" in tools[0]["state"]["input"]
                assert "Read file rate7.py, lines 1-1" in evidence(rr[-1])[0]
                assert "1: RATE = 35" in evidence(rr[-1])[0]
                out[case] = "accepted with correct selection"
                continue
        assert tools[0]["state"]["status"] == "error", case
        assert not any("RATE = " in t or probe.SENTINEL in t for t in evidence(rr[-1]))
        out[case] = "rejected"
    return out


def main(args):
    if args == ["smoke"]:
        print(group(2, 0, False))
        return
    if args == ["negative"]:
        print(json.dumps(negative(), sort_keys=True))
        return
    if args:
        raise SystemExit("expected no arguments, smoke or negative")
    for size in (2, 4, 8):
        for n in (False, True):
            for i in range(size):
                print(json.dumps(group(size, i, n), sort_keys=True), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
