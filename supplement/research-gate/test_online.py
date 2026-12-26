"""Check phase separation and event accounting without loading MLX or a dataset."""

from unittest import TestCase, main

from online import as_decision, digest, first, indices, pending_choice


class TestOnline(TestCase):
    def setUp(self):
        self.tasks = [
            {"id": i, "source": "x", "examples": [("1", "2")]} for i in range(7)
        ]
        self.checks, self.calls = [], []

    def find(self, task, code, original):
        self.assertTrue(original)
        self.assertEqual(code, task["source"])
        key = task["id"]
        n = (1, 0, 2, 1, 1, 1, 1)[key]
        candidate = "y" if n else None
        return candidate, {
            "n": n,
            "labels": [{"trial": 2}] * n,
            "timeouts": int(key == 4),
            "aborted": key == 5,
            "wall_ms": 1,
            "sha": digest(candidate),
        }

    def ask(self, task):
        key = task["id"]
        self.calls.append(key)
        return {"text": "z", "green": key == 2}

    def check(self, task, text):
        key = task["id"]
        self.checks.append(key)
        return {"text": text, "green": key != 6}

    def test_journal_gap(self):
        routes = []
        events = [
            first(
                t, self.ask, finder=self.find, checker=self.check, stage=routes.append
            )
            for t in self.tasks[:3]
        ]
        self.assertEqual([r["id"] for r in routes], [1, 2])
        for logged in ([1], [1, 2]):
            pending = pending_choice("first", events[:2], logged, 2, routes)
            self.assertEqual(dict(pending, model=events[2]["model"]), events[2])
        self.assertIsNone(pending_choice("first", events, [1, 2], None, routes))
        for bad in ([0], [2, 1], [1, 2, 3]):
            with self.assertRaises(ValueError):
                pending_choice("first", events[:2], bad, 2, routes)
        with self.assertRaises(ValueError):
            pending_choice("first", events[:2], [1, 2], 2, routes[:1])
        with self.assertRaises(ValueError):
            pending_choice("first", events[:2], [1], 2, [dict(routes[0], id=2)])

    def test_all_stages(self):
        path = [
            first(t, self.ask, finder=self.find, checker=self.check) for t in self.tasks
        ]
        self.assertEqual(self.checks, [0, 3, 6])
        self.assertEqual(self.calls, [1, 2, 4, 5, 6])
        self.assertEqual(indices(self.tasks, path, "first"), list(range(7)))
        self.assertEqual(indices(self.tasks, path, "budget"), [1, 4])
        self.assertEqual(indices(self.tasks, path, "shadow"), [0, 3])
        self.calls.clear()
        second = [
            first(t, self.ask, r, finder=None, checker=None)
            for t, r in zip(self.tasks, path, strict=True)
        ]
        self.assertEqual(self.calls, [1, 2, 4, 5, 6])
        self.assertEqual(list(map(as_decision, path)), list(map(as_decision, second)))
        self.assertEqual(indices(self.tasks, second, "shadow"), [0, 3])


if __name__ == "__main__":
    main()
