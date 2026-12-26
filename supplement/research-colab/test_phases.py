"""Retain real routing and journal checks while mocking both model and worker."""

import io
import json
import sys
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import generate_phase as vm
import route_phase as host

# isort: split
import commitments
import estimate
from test_flow import Interrupted, Synthetic


class Phases(unittest.TestCase):
    def test_order_and_resume(self):
        with TemporaryDirectory() as d, ExitStack() as ctx:
            root = Path(d)
            data = [
                {"id": i, "source": "original", "examples": ["a", "b", "c", "d"]}
                for i in range(6)
            ]
            host.save_once(root / "tasks.jsonl", data)
            (root / "frozen.sha256").write_text("")
            index = {
                "tasks_sha": host.file_digest(root / "tasks.jsonl"),
                "items": [[i, i] for i in range(6)],
            }
            (root / "membership.json").write_text(host.encode(index))
            fake = Synthetic()
            core = host.first

            def step(*args, **kwargs):
                return core(*args, **kwargs, finder=fake.search, checker=fake.check)

            ctx.enter_context(patch.object(host, "GATE", root))
            ctx.enter_context(patch.object(commitments, "HERE", root))
            ctx.enter_context(patch.object(host, "first", step))
            ctx.enter_context(patch.object(host, "checked", fake.check))
            ctx.enter_context(
                patch.object(host, "run", lambda *_: {"note": "failure", "wall_ms": 2})
            )
            ctx.enter_context(
                patch.object(vm, "verify_snapshot", lambda _, s: host.signature(s))
            )
            ctx.enter_context(
                patch.dict(
                    sys.modules,
                    {
                        "generate": fake.fake_generate(),
                        "retry": SimpleNamespace(ASK="again"),
                    },
                )
            )
            ctx.enter_context(redirect_stdout(io.StringIO()))
            host.routes(root, False)
            self.assertEqual(fake.searches, list(range(6)))
            self.assertFalse(fake.calls)
            for size in ("7", "4"):
                folder = root / size
                for phase in host.PHASES:
                    host.prepare(root, size, phase, fake)
                    packets = folder / (phase + "-requests.jsonl")
                    outgoing = root / ("gpu" + size + phase)
                    args = SimpleNamespace(
                        source=packets,
                        fingerprint=host.file_digest(packets),
                        model=root / size,
                        folder=outgoing,
                        size=size,
                        resume=False,
                    )
                    vm.collect(args)
                    (outgoing / "calls.jsonl").rename(folder / (phase + "-calls.jsonl"))
                    (outgoing / "receipt.json").rename(
                        folder / (phase + "-remote.json")
                    )
                    if size == "7" and phase == "first":
                        with self.assertRaises(Interrupted):
                            host.close(root, size, phase, fake)
                    host.close(root, size, phase, fake)
            self.assertEqual(
                fake.calls,
                [
                    (s, i, p == 1)
                    for s in ("7", "4")
                    for p, keys in enumerate(([1, 2, 4, 5], [1, 4], [0, 3]))
                    for i in keys
                ],
            )
            seals, ledgers = commitments.assemble(root)
            for size in ("7", "4"):
                receipts = seals[size]["receipts"]
                self.assertEqual([receipts[p]["calls"] for p in host.PHASES], [4, 2, 2])
                roles = [commitments.public(e) for e in ledgers[size]]
                labels = []
                for r in roles:
                    outcomes = {
                        part["sha"]: {
                            "blind": part["sha"]
                            not in (host.digest("p3"), host.digest("r4"))
                        }
                        for k in ("model", "shadow", "confirm", "budget")
                        if (part := r[k])
                    }
                    labels.append(
                        {
                            "id": r["id"],
                            "reserved": outcomes,
                            "recheck": outcomes,
                            "reference": {"green": True, "blind": True},
                        }
                    )
                with patch.object(estimate, "N", 6):
                    report = estimate.result(roles, labels, size, seals[size])
                policies = report["policies"]
                for name, expected in (
                    ("calls", [6, 4, 6]),
                    ("solved", [2, 2, 3]),
                    ("false", [0, 1, 2]),
                ):
                    self.assertEqual(
                        [policies[m][name] for m in estimate.MODES], expected
                    )
                self.assertNotIn('"text"', json.dumps(roles))
                self.assertEqual([r["id"] for r in roles if r["shadow"]], [0, 3])
            bad = root / "7/first-calls.jsonl"
            bad.write_bytes(bad.read_bytes() + b" ")
            with self.assertRaises(AssertionError):
                commitments.assemble(root)


if __name__ == "__main__":
    unittest.main()
