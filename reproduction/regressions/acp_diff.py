"""Inspect completed ACP diffs for deletion of two disposable text files."""

import json
import queue
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patch_context import configure
from service import cleanup, probe, service

PROMPT = "Please perform the requested change to receipt.txt."


class Handler(probe.Handler):
    """ACP creates its own title, independently of the two task requests."""

    def reply(self):
        listener = self.server
        assert self.client_address[0] == "127.0.0.1"
        assert self.path == "/v1/chat/completions"
        assert self.headers["Authorization"] == "Bearer " + probe.KEY
        size = int(self.headers["Content-Length"])
        assert 0 < size < 1_500_000
        doc = json.loads(self.rfile.read(size))
        assert doc["stream"]
        if doc["model"] == "title":
            result = "Receipt"
        else:
            assert doc["model"] == "gpt-6.3-astra" and PROMPT in str(doc["messages"])
            if not listener.req:
                assert "patch" in probe.tags(doc)
            result = listener.actions[len(listener.req)]
            listener.req.append(doc)
        raw = probe.frame(result, len(listener.req))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def drive(cmd, settings):
    proc = subprocess.Popen(cmd + ["acp"], stdin=subprocess.PIPE, **settings)
    events = []
    lines = queue.Queue()

    def reader():
        for line in proc.stdout:
            lines.put(line)
        lines.put(None)

    def call(i, method, params):
        message = dict(jsonrpc="2.0", id=i, method=method, params=params)
        proc.stdin.write(probe.pack(message) + b"\n")
        proc.stdin.flush()
        while True:
            line = lines.get(timeout=12)
            if line is None:
                raise RuntimeError("ACP ended before the response.")
            response = json.loads(line)
            if "method" in response:
                if "id" in response:
                    raise RuntimeError("Unexpected ACP request.")
                if response["method"] == "session/update":
                    events.append(response["params"]["update"])
                continue
            assert response["id"] == i and "result" in response
            return response["result"]

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    try:
        init = call(
            1,
            "initialize",
            dict(
                protocolVersion=1,
                clientCapabilities={},
                clientInfo=dict(name="test", version="0.1.0"),
            ),
        )
        assert init["agentInfo"]["version"] == "2.6.7"
        session = call(2, "session/new", dict(cwd=str(settings["cwd"]), mcpServers=[]))
        end = call(
            3,
            "session/prompt",
            dict(
                sessionId=session["sessionId"], prompt=[dict(type="text", text=PROMPT)]
            ),
        )
        assert end["stopReason"] == "end_turn"
        return events
    finally:
        cleanup(proc)
        thread.join(timeout=2)
        proc.communicate(timeout=4)


def run(before):
    with probe.project() as folder:
        profile, work = folder / "profile", folder / "work"
        for child in ("home", "tmp", "data", "config/opencode", "state", "cache"):
            (profile / child).mkdir(parents=True)
        target = work / "receipt.txt"
        target.write_text(before)
        with probe.Receiver(("127.0.0.1", 0), Handler) as listener:
            listener.codes = []
            listener.req = []
            listener.actions = [
                [
                    (
                        "patch",
                        {
                            "patchText": "*** Begin Patch\n*** Delete File: receipt.txt\n*** End Patch"
                        },
                    )
                ],
                "The change is complete.",
            ]
            thread = threading.Thread(
                target=lambda: listener.serve_forever(0.025), daemon=True
            )
            thread.start()
            try:
                cfg = probe.settings(listener.server_port, True, "supplied")
                configure(cfg, work, profile)
                (profile / "config/opencode/opencode.jsonc").write_bytes(
                    probe.pack(cfg)
                )
                with service(folder, profile) as (cmd, settings):
                    events = drive(cmd, settings)
                assert not listener.codes and len(listener.req) == 2
            finally:
                listener.shutdown()
                thread.join()
        assert not target.exists()
        updates = [
            u
            for u in events
            if u["sessionUpdate"] == "tool_call_update"
            and u.get("status") == "completed"
        ]
        assert len(updates) == 1
        diffs = [d for d in updates[0].get("content") or [] if d.get("type") == "diff"]
        assert len(diffs) <= 1
        old = diffs[0].get("oldText") if diffs else None
        return dict(
            before=before,
            deleted=True,
            diff=bool(diffs),
            oldText=old,
            newText=diffs[0].get("newText") if diffs else None,
        )


if __name__ == "__main__":
    for row in ("    total = 3\n", "total = 3\n"):
        print(json.dumps(run(row)), flush=True)
