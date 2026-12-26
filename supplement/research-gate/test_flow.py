"""Exercise the journals and report with a synthetic client, including an interruption."""

from contextlib import ExitStack, redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

import commitments
import estimate
import online
from checkpoint import signature
from online import digest, encode


class Interrupted(Exception):
    pass


class Synthetic:
    def __init__(self):
        self.calls = []
        self.searches = []
        self.interrupt = True

    def apply_chat_template(self, messages, **_):
        return encode(messages)

    def call(self, model, tok, messages, cap):
        if cap == 64:
            return {}
        k = messages[0]["key"]
        retry = len(messages) > 1
        self.calls.append((model, k, retry))
        text = f"r{k}" if retry else f"m{k}"
        return dict(
            text=text,
            prompt_sha=digest(encode(messages)),
            answer_sha=digest(text),
            first_ms=10,
            ms=20,
            stop="stop",
            input=10 + int(retry),
            output=4,
        )

    def search(self, t, source, flag):
        i = t["id"]
        self.searches.append(i)
        count = [1, 0, 2, 1, 1, 0][i]
        code = f"p{i}" if count else None
        return code, dict(
            sha=digest(code),
            n=count,
            runs=10,
            examined=8,
            wall_ms=1,
            timeouts=int(i == 4),
            labels=[{"trial": 1}] * count,
        )

    def check(self, t, text):
        if self.interrupt and text == "m1":
            self.interrupt = False
            raise Interrupted()
        return dict(
            text=text,
            sha=digest(text),
            valid=True,
            check_ms=1,
            green=text in {"p0", "p3", "m2", "m3", "r1", "r4"},
        )

    def fake_generate(self):
        return SimpleNamespace(
            load=lambda path: (Path(path).name, self),
            call=self.call,
            prompt=lambda t, method: [{"key": t.get("id")}],
        )


class Exercise(TestCase):
    def test_flow(self):
        with TemporaryDirectory() as tmp, ExitStack() as ctx:
            root = Path(tmp)
            inputs = [
                dict(id=i, examples=["a", "b", "c", "d"], source="original")
                for i in range(6)
            ]
            (root / "tasks.jsonl").write_text("".join(encode(t) + "\n" for t in inputs))
            (root / "frozen.sha256").write_text("")
            manifest = dict(
                tasks_sha=online.file_digest(root / "tasks.jsonl"),
                items=[[i, i] for i in range(6)],
            )
            (root / "membership.json").write_text(encode(manifest))
            fake = Synthetic()
            for module in (online, commitments, estimate):
                ctx.enter_context(patch.object(module, "HERE", root))
            ctx.enter_context(patch.object(estimate, "N", 6))
            ctx.enter_context(
                patch.dict(
                    sys.modules,
                    {
                        "generate": fake.fake_generate(),
                        "retry": SimpleNamespace(ASK="again"),
                    },
                )
            )
            ctx.enter_context(
                patch.object(online, "verify_snapshot", lambda p, s: signature(s))
            )
            ctx.enter_context(patch.object(online, "checked", fake.check))
            orig = online.first

            def local(*args, **kwargs):
                return orig(*args, **kwargs, finder=fake.search, checker=fake.check)

            ctx.enter_context(patch.object(online, "first", local))
            ctx.enter_context(
                patch.object(online, "run", lambda *_: {"wall_ms": 2, "note": "wrong"})
            )
            with redirect_stdout(io.StringIO()):
                with self.assertRaises(Interrupted):
                    online.execute(root, "7", root / "7", False)
                online.execute(root, "7", root / "7", True)
                online.execute(root, "4", root / "4", False)
            self.assertEqual(fake.searches, list(range(6)))
            # Both models issue four rewrites, two retries, then two shadow calls.
            expected = [
                (s, i, group == 1)
                for s in ("7", "4")
                for group, seq in enumerate(([1, 2, 4, 5], [1, 4], [0, 3]))
                for i in seq
            ]
            self.assertEqual(fake.calls, expected)
            seals, data = commitments.assemble(root)
            self.assertTrue(seals["7"]["receipts"]["first"]["resumed"])
            for size in seals:
                numbers = list(map(commitments.public, data[size]))
                labels = []
                for r in numbers:
                    outcomes = {
                        z["sha"]: {
                            "blind": z["sha"] not in (digest("p3"), digest("r4"))
                        }
                        for k in ("model", "shadow", "confirm", "budget")
                        if (z := r[k])
                    }
                    labels.append(
                        dict(
                            id=r["id"],
                            reserved=outcomes,
                            recheck=outcomes,
                            reference={"green": True, "blind": True},
                        )
                    )
                report = estimate.result(numbers, labels, size, seals[size])
                policies = report["policies"]
                self.assertEqual(
                    [policies[k]["calls"] for k in estimate.MODES], [6, 4, 6]
                )
                self.assertEqual(
                    [policies[k]["solved"] for k in estimate.MODES], [2, 2, 3]
                )
                self.assertEqual(
                    [policies[k]["false"] for k in estimate.MODES], [0, 1, 2]
                )
                self.assertEqual(report["paired"]["first"]["wins"], 1)
                self.assertEqual(report["paired"]["first"]["losses"], 1)
                self.assertEqual(report["paired"]["budget"]["wins"], 2)
                self.assertEqual(report["paired"]["budget"]["losses"], 1)
                public_json = json.dumps(numbers)
                self.assertNotIn('"text"', public_json)
                self.assertNotIn('"raw"', public_json)
                self.assertNotIn('"source_pick"', public_json)


if __name__ == "__main__":
    main()
