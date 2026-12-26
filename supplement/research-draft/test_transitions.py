"""Exercise the inert data matcher and check the step identity."""

from copy import deepcopy
from itertools import product
import json
import unittest

from transitions import common, drafted_ids, event, measure


class Transitions(unittest.TestCase):
    def fixture(self, path="/workspace/demo/foo.py"):
        args = {"command": "create", "path": path, "file_text": "pass"}
        call = {"name": "str_replace_editor", "arguments": json.dumps(args)}
        before = {"role": "assistant", "tool_calls": [{"id": "x", "function": call}]}
        after = {
            "role": "tool",
            "name": "str_replace_editor",
            "tool_call_id": "x",
            "content": "File created successfully at: " + path,
        }
        return before, after

    def test_paths(self):
        before, after = self.fixture()
        self.assertEqual(event(before, after)["file_text"], "pass")
        for bad in (
            "a.py",
            "/tmp/x.py",
            "/workspace/f/p/y.py",
            "/workspace/../x.py",
            "/workspace/a/f.py\n",
            "/workspace/demo/-i.py",
            "/workspace/d/s t.py",
            "/workspace/t/a.go",
            "/workspace/a/.py",
        ):
            self.assertIsNone(event(*self.fixture(bad)))
            with self.assertRaises(ValueError):
                drafted_ids(bad, list)

    def test_receipt(self):
        before, after = self.fixture()
        for k in after:
            changed = dict(after)
            changed[k] += "x"
            self.assertIsNone(event(before, changed))
        for s in ("{}", "not structured", "[]", "null"):
            t = deepcopy(before)
            t["tool_calls"][0]["function"]["arguments"] = s
            self.assertIsNone(event(t, after))
        before["tool_calls"] *= 2
        self.assertIsNone(event(before, after))

    def test_exact(self):
        pair = list(self.fixture())
        expected = (
            "<tool_call>\n<function=execute_bash>\n<parameter=command>\n"
            "cd /workspace/demo && python foo.py\n</parameter>\n"
            "</function>\n</tool_call><|im_end|>"
        )
        for tail in (expected, expected + " ", "explanation", expected[:-4]):
            data = pair + [{"role": "assistant", "content": tail}]

            def render(m):
                return m.get("content", "created")

            _, _, n, _, [(i, w, d, k, _, _)] = measure("r", "i", data, list, render)
            self.assertEqual((n, i), (2, 2))
            self.assertEqual(w == d == k, tail == expected)

    def test_step_arithmetic(self):
        # 2 represents the stop token. It occurs exactly once, at the end.
        texts = [p + (2,) for n in range(5) for p in product(range(2), repeat=n)]
        for target, candidate in product(texts, repeat=2):
            n, k = len(target), common(target, candidate)
            obtained = []
            for a, b in zip(target, candidate):
                obtained.append(a)
                if a != b or a == 2:
                    break
            self.assertEqual(len(obtained), min(n, k + 1))
            self.assertEqual(obtained, list(target[: len(obtained)]))


if __name__ == "__main__":
    unittest.main()
