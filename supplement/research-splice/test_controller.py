"""Independent streaming replay of the recorded decisions, with no hidden inputs."""

import sys
import unittest
from collections import Counter
from itertools import product
from pathlib import Path

from controller import Decision, Reply, Rule, Search, propose


def replay(rule, visible, has_examples=True):
    calls = Counter()

    def get(k):
        calls[k] += 1
        assert calls[k] == 1
        if k == "retry":
            assert calls["rewrite"] and not visible["rewrite"]
        if k in ("rewrite", "retry"):
            return Reply(k, bool(visible[k]), "" if visible[k] else "example failed")
        assert has_examples
        if k == "local":
            assert calls["rewrite"] and not visible["rewrite"]
        return Search(k if visible[k] else None, visible[k])

    def retry(first):
        assert first.text == "rewrite" and first.feedback == "example failed"
        return get("retry")

    answer = propose(
        rule,
        rewrite=lambda: get("rewrite"),
        retry=retry,
        on_source=lambda: get("source"),
        on_rewrite=lambda first: get("local"),
        has_examples=has_examples,
    )
    assert answer.requests == calls["rewrite"] + calls["retry"]
    return answer


class TestController(unittest.TestCase):
    def test_early(self):
        visible = {"source": 2, "rewrite": 1}
        self.assertEqual(replay(Rule.BEFORE, visible), Decision("source", "source", 0))
        self.assertEqual(
            replay(Rule.BEFORE_UNIQUE, visible), Decision("rewrite", "rewrite", 1)
        )
        self.assertEqual(
            replay(Rule.BEFORE, visible, False), Decision("rewrite", "rewrite", 1)
        )

    def test_unique_original_after_failure(self):
        for n in range(3):
            d = replay(Rule.SOURCE_UNIQUE, {"source": n, "rewrite": 0, "retry": 1})
            actual = ("source", 1) if n == 1 else ("retry", 2)
            self.assertEqual((d.proposal, d.requests), actual)
        d = replay(Rule.SOURCE_UNIQUE, {"rewrite": 1})
        self.assertEqual((d.proposal, d.requests), ("rewrite", 1))

    def test_distinct(self):
        for count, late in product(range(3), range(2)):
            visible = {"rewrite": 0, "local": count, "retry": late}
            d = replay(Rule.UNIQUE_DEFER, visible)
            self.assertEqual(d.requests, 1 if count == 1 else 2)
            correct = (
                "local"
                if count == 1
                else "retry"
                if late
                else "local"
                if count
                else None
            )
            self.assertEqual(d.proposal, correct)
            d = replay(Rule.DEFER, visible)
            self.assertEqual(
                d.proposal, "retry" if late else "local" if count else None
            )
            self.assertEqual(d.requests, 2)

    def test_empty(self):
        for rule in Rule:
            self.assertEqual(
                replay(rule, {"rewrite": 0, "retry": 0}, False),
                Decision(None, "no-acceptance", 2),
            )
        with self.assertRaises(ValueError):
            Search("x", 0)
        with self.assertRaises(ValueError):
            Reply(None, True)
        with self.assertRaises(ValueError):
            replay("unknown", {})


def check(paths):
    import analysis
    import ordering
    from experiment import rows

    for path in paths:
        count = 0
        for r in rows(path):
            if not r["meta"]["rewrite"]["green"]:
                assert "retry" in r["calls"]
            # These are the only task-dependent data given to the controller.
            visible = {
                k: int(v["green"])
                for k, v in r["meta"].items()
                if k in ("rewrite", "retry")
            }
            visible.update(
                source=r["local"]["source"]["n"], local=r["local"]["rewrite"]["n"]
            )
            for rule in Rule:
                picked = replay(rule, visible, r["examples"])
                # Only now can the separate scoring side consult the test results.
                if rule.value in ordering.POLICIES:
                    ref = ordering.apply(r, rule.value)[0]
                else:
                    ref = analysis.path(r, rule.value)
                passed = False
                if picked.route != "no-acceptance":
                    if picked.route in ("source", "local"):
                        m = r["local"][
                            "source" if picked.route == "source" else "rewrite"
                        ]
                    else:
                        m = r["meta"][picked.route]
                    passed = m["blind"] and m["pack"]
                assert (picked.requests, picked.proposal is not None, passed) == (
                    ref.calls,
                    ref.green,
                    ref.good,
                )
                count += 1
        print(path.name, count, "decisions verified")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        check([Path(s) for s in sys.argv[1:]])
    else:
        unittest.main()
