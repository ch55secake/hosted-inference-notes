"""Fabricated chronology. Run this file without options, or request JSON lines."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import timing
from contrasts import reduce as compare
from finalize import Boundary
from inbox import Order
from ledger import MS
from resume import session

from example_session import event, notice, tool


def launches():
    return [
        dict(
            id=i,
            argv=["pytest", "-q"],
            root="/demo",
            started_ns=a * MS,
            total_ns=n * MS,
            exit_code=v,
            pid=10 + i,
            execution_ns=(n - 30) * MS,
            upload_files=i != 1,
            workspace="w",
            builder="b",
            revision="head",
        )
        for i, a, n, v in ((1, 1500, 800, 0), (2, 5300, 220, 1), (3, 7300, 220, 0))
    ]


def finished(i, description):
    return event(
        i,
        "b",
        "b",
        dict(type="text", text=description, native=dict(phase="final_answer")),
        done=True,
    )


def events():
    def check(i, job):
        t = tool("shell", command="nova --compact pytest -q", key=str(job))
        a = 1000 * (i + 1)
        t["time"] = dict(
            created=a + 100, ran=a + (460 if not i else 260), completed=a + 500
        )
        return event(i, "a", "a", t)

    def answer(job, at, diagnostic=""):
        return notice(str(job), int(job == 2)) | dict(
            created=at, body=diagnostic + "\nnova history logs " + str(job)
        )

    def patch(i, a):
        t = tool("patch")
        t["time"] = dict(created=a - 100, ran=a, completed=a + 50)
        file = t["state"]["metadata"]["files"][0]
        file["file"] = "price.py"
        if i == 5:
            file["patch"] = "@@ -4 +4 @@\n-return subtotal + 2\n+return subtotal + 1\n"
        z = event(i, "a", "b", t)
        z["message"]["time"].update(streamed=a + 60, completed=a + 80)
        return z

    rows = [
        check(0, 1),
        patch(1, 4090),
        answer(1, 4600),
        check(4, 2),
        answer(2, 5800, "price.py:4: error: wrong fee\n4 | return subtotal + 2"),
        patch(5, 6500),
        check(6, 3),
        answer(3, 7800),
        finished(7, "Corrected the fee."),
    ]
    for row in rows:
        if row["kind"] == "assistant":
            row["wd"] = "/demo"
    return rows


def stream():
    for mid in ("first", "second"):
        for typ in ("step_start", "text", "step_finish"):
            part = dict(sessionID="sample", messageID=mid)
            if typ == "step_finish":
                part.update(reason="stop")
            if typ == "text":
                part.update(text="Submitted." if mid == "first" else "Result received.")
            yield dict(type=typ, part=part, sessionID="sample")


def queue():
    def api(kind, **kw):
        return "session." + kind, dict(sessionID="sample", **kw)

    def call(tool, key, **meta):
        fields = dict(assistantMessageID="a" + key, id=key)
        yield api("tool.input.started", name=tool, **fields)
        yield api("tool.called", **fields)
        yield api("tool.success", metadata=meta, **fields)

    yield from call("shell", "1", shellID="check", status="running")
    metadata = dict(source="shell", shellID="check", state="completed", exit=0)
    item = dict(type="synthetic", payload=dict(metadata=metadata))
    yield api("inbox.enqueued", inboxID="entry", item=item)
    yield from call("edit", "2", files=[dict(file="price.py")])
    yield api("inbox.delivered", inboxID="entry")


def demo():
    data = events()
    groups = [((1, 1), data)]
    near = timing.in_memory(launches())
    c = timing.reduce(groups, near)["confirmed_cross_zero"]
    clash = compare(groups, near)["next_discord"]
    after_stop = session(data[:2] + [finished(3, "Submitted.")] + data[2:])
    watch = Order("sample")
    for kind, record in queue():
        note = watch.feed(kind, record)
    boundary = Boundary()
    for entry in stream():
        boundary.feed(entry)
    mark = boundary.close(0, drained=True)
    assert c["last_in_flight_1000"] == 1 and clash["near_coordinate"] == 1
    assert (
        after_stop["reports"]["check_again"] == 1
        and note.later_edit
        and mark.message == "second"
    )
    print("The next reply began at 2.00 s. The build passed at 2.30 s.")
    print("The reply issued an edit at 4.09 s. The pass arrived at 4.60 s.")
    print("The edited version failed a repeat. A later correction passed.")
    print("A queue observer can flag the intervening edit without reading any file.")
    print("In a separate two-stop example, only the second reply closes the command.")


if __name__ == "__main__":
    options = {"events": events, "builds": launches, "queue": queue, "cli": stream}
    if not sys.argv[1:]:
        demo()
    elif len(sys.argv) == 2 and sys.argv[1] in options:
        for obj in options[sys.argv[1]]():
            print(json.dumps(obj, sort_keys=True))
    else:
        raise SystemExit("optional argument is events, builds, queue or cli")
