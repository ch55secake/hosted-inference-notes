"""A real local background shell, edits and a receiver-side version advisory."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from plan import CASES, plan
from receipt import Receipt, advisory

sys.path.insert(0, str(HERE.parent / "checks"))
# Avoid importing the file of the same name when loaded from other test modules.
import importlib.util

spec = importlib.util.spec_from_file_location(
    "controlled_checks", HERE.parent / "checks" / "client.py"
)
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)
probe = control.probe
probe.TITLE = "Verify the ticket total"
probe.PROMPT = "Check that rate and fee sum to 20 and keep the requested edits."
NAMES = ("rate.txt", "fee.txt", "memo.txt")
PROGRAM = control.PYTHON + "verify_price.py"
OUTPUT = "Finished the two-component check."
SCRIPT = """from pathlib import Path
import time,sys,json
def gate(n,mark):
    Path("stage.txt").write_text(mark)
    for _ in range(1400):
        v=Path("gate.txt").read_text()
        if v and int(v)>=n:return
        time.sleep(0.005)
    raise SystemExit(69)

gate(1,'ready')
a=Path("rate.txt").read_bytes()
gate(2,'first')
b=Path("fee.txt").read_bytes()
exitcode=int(int(a)+int(b)!=20)
Path("bundle.json").write_text(json.dumps([a.hex(),b.hex(),exitcode]))
gate(3,'checked')
print("Finished the two-component check.",flush=True)
Path("stage.txt").write_text("returned")
raise SystemExit(exitcode)
"""


def wait(work, stage):
    for _ in range(1000):
        if (work / "stage.txt").read_text() == stage:
            return
        time.sleep(0.005)
    raise RuntimeError("gate timed out at " + stage)


def current(work):
    return {k: (work / k).read_bytes() for k in (*NAMES[:2], "verify_price.py")}


class Trial:
    def __init__(self, name):
        self.case = CASES[name]
        self.moves = 0
        self.work = None
        self.observation = None
        self.issued = None
        self.published = None
        self.note_index = None
        self.extra = None
        self.counter = 0

    def configure(self, cfg, work, profile):
        assert cfg["providers"]["lab"]["settings"]["baseURL"].startswith(
            "http://127.0.0.1:"
        )
        cfg["agents"]["build"]["steps"] = 15
        cfg["agents"]["build"]["permissions"].append(
            dict(action="shell", resource="*", effect="allow")
        )
        self.work = work

    def gate(self, step, mark):
        (self.work / "gate.txt").write_text(str(step))
        wait(self.work, mark)

    def readset(self):
        a, b, z = json.loads((self.work / "bundle.json").read_bytes())
        return {
            "rate.txt": bytes.fromhex(a),
            "fee.txt": bytes.fromhex(b),
            "verify_price.py": SCRIPT.encode(),
        }, z

    def receive(self, doc):
        # A single controlled job. Its input receipt comes only from the test harness.
        # The marker locates the fixture notice and is never the source of its version.
        notice = [
            (j, v)
            for j, v in enumerate(doc["messages"])
            if v["role"] == "user" and OUTPUT in str(v.get("content"))
        ]
        if not notice:
            return False
        assert len(notice) == 1
        index, item = notice[0]
        content = item["content"]
        assert (
            content.startswith("<background-result ")
            and 'state="completed"' in content
            and content.endswith("</background-result>")
        )
        self.note_index = self.counter
        observed, status = self.readset()
        assert ("Exit code: 1" in content) == (status == 1)
        r = Receipt.capture("fixture", status, observed, complete=self.case.trust)
        now = current(self.work)
        relation = r.compare("fixture", now, complete=True)
        note = advisory(relation, changed=self.moves > 0)
        # Pass a side label alongside the original, leaving each provider byte alone.
        wire = probe.pack(doc)
        local = probe.pack(dict(index=index, text=note))
        side = json.loads(local)
        assert (
            side["index"] == index and side["text"] == note and probe.pack(doc) == wire
        )
        self.extra = len(local)
        self.published = (status, relation, observed, now)
        return True

    def __call__(self, doc):
        self.counter += 1
        if self.counter == 1:
            return [("read", dict(path=k)) for k in NAMES]
        if self.counter == 2:
            self.original = current(self.work)
            return [("shell", dict(command=PROGRAM, background=True))]
        if self.receive(doc):
            assert self.moves == len(self.case.edits)
            return "Check recorded."
        if self.counter == 3:
            wait(self.work, "ready")
        c = self.case
        if (
            self.moves == c.first
            and self.issued is None
            and self.counter == 3 + self.moves
        ):
            self.gate(1, "first")
        if (
            self.moves == c.second
            and self.issued is None
            and self.counter == 3 + self.moves
        ):
            self.gate(2, "checked")
        release = c.release if c.release is not None else len(c.edits)
        if self.moves == release and self.issued is None:
            self.issued = self.readset()[0] == current(self.work)
            self.gate(3, "returned")
            time.sleep(0.18)
        if self.moves < len(c.edits):
            k, next_value = c.edits[self.moves]
            old = (self.work / NAMES[k]).read_text().strip()
            assert old and int(old) != next_value
            self.moves += 1
            return [
                ("edit", dict(path=NAMES[k], oldString=old, newString=str(next_value)))
            ]
        assert self.counter < 10
        time.sleep(0.05)
        return [("read", dict(path=NAMES[2]))]


def trial(name):
    t = Trial(name)
    c = t.case
    a, b = c.start
    init = {k: str(v) + "\n" for k, v in zip(NAMES, (a, b, 0), strict=True)}
    init.update(
        {
            "verify_price.py": SCRIPT,
            "gate.txt": "0",
            "stage.txt": "new",
            "bundle.json": "[]",
        }
    )
    req, tools, store = probe.run(
        [t] * 11, extension=False, custom=t.configure, files=init
    )
    assert t.published and t.note_index == len(req) == t.counter
    assert store["stage.txt"] == "returned" and store["verify_price.py"] == SCRIPT
    assert all(v["state"]["status"] == "completed" for v in tools)
    assert sum(v["tool"] == "edit" for v in tools) == len(c.edits)
    (job,) = [v for v in tools if v["tool"] == "shell"]
    meta = job["state"]["metadata"]["metadata"]
    assert meta["status"] == "running" and meta["shellID"]
    (msg,) = [
        z["content"]
        for z in req[-1]["messages"]
        if z["role"] == "user" and OUTPUT in str(z.get("content"))
    ]
    assert ('id="' + meta["shellID"] + '"') in msg
    assert tuple(int(store[k]) for k in NAMES) == c.states()[-1]
    status, relation, observation, now = t.published
    ref = c.oracle()
    assert (status, observation == now, t.original == now, t.issued) == (
        ref["status"],
        ref["current"],
        ref["same"],
        ref["issued"],
    )
    assert relation == (
        "unknown" if not c.trust else "current" if ref["current"] else "different"
    )
    return dict(
        case=name,
        exit=status,
        reference=ref["reference"],
        equal=observation == now,
        relation=relation,
        launch_equal=t.original == now,
        release_equal=t.issued,
        edits=t.moves,
        requests=len(req),
        tools=len(tools),
        label_bytes=t.extra,
        unchanged=True,
    )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("no arguments or smoke")
    for b, name in plan():
        if sys.argv[1:] and (
            b
            or name
            not in ("pass", "old_pass", "middle", "late_equal", "split", "delayed")
        ):
            continue
        print(
            json.dumps(
                trial(name) | dict(block=b), sort_keys=True, separators=(",", ":")
            ),
            flush=True,
        )
