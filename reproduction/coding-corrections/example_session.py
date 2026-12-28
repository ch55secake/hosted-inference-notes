"""A fictitious session projection. No filesystem or network access."""

import json


def tool(name, *, code=None, key=None, body="", command="pytest -q"):
    args = {}
    meta = {}
    if name == "shell":
        args["command"] = command
        if key is not None:
            meta.update(shellID=key, status="running")
        else:
            meta.update(exit=code)
    if name == "patch":
        meta["files"] = [
            dict(
                file="/demo/price.py",
                status="modified",
                patch="@@ -4 +4 @@\n-return subtotal + 1\n+return subtotal + 2\n",
            )
        ]
    if name == "read":
        args["path"] = "/demo/price.py"
    return dict(
        type="tool",
        name=name,
        state=dict(
            status="completed",
            input=args,
            metadata=meta,
            content=[dict(type="text", text=body)],
        ),
    )


def event(i, before, after, *parts, done=False):
    start = 1000 * (i + 1)
    ticks = dict(
        created=start,
        firstToken=start + 20,
        streamed=start + 700,
        completed=start + 720,
    )
    msg = dict(
        time=ticks,
        tokens=dict(input=15, output=6, reasoning=4),
        snapshot=dict(start=before, end=after),
        finish="stop" if done else "tool-calls",
    )
    return dict(kind="assistant", message=msg, parts=parts, linked=True)


def notice(key="work", code=1):
    return dict(
        kind="notice",
        metadata=dict(shellID=key, state="completed", exit=code, source="shell"),
    )


def sample():
    # An asynchronous failure only becomes actionable after the intervening read.
    yield event(0, "a", "a", tool("shell", code=0))
    yield event(1, "a", "b", tool("patch"))
    yield event(2, "b", "b", tool("shell", key="work"))
    yield event(
        3,
        "b",
        "b",
        tool(
            "read",
            body="Read file /demo/price.py, lines 4 to 4\n4: return subtotal + 2",
        ),
    )
    yield notice()
    yield event(4, "b", "a", tool("patch"))
    yield event(5, "a", "a", tool("shell", code=0, body="5 passed"))
    txt = dict(
        type="text",
        text="The price check passed.",
        native=dict(phase="final_answer"),
        stored=[7100, 7650],
    )
    yield event(6, "a", "a", txt, done=True)


if __name__ == "__main__":
    for record in sample():
        print(json.dumps(record, separators=(",", ":")))
