"""Audit format selection and the development counterexample without a model."""

import json
import unittest

from forms import FINAL, HERE, check, render


class TestForms(unittest.TestCase):
    def test_shapes(self):
        path = "/workspace/data/check_n.py"
        plain = '{"name": "run_python", "arguments": {"path": "' + path + '"}}'
        for kind, body in (
            ("plain", plain),
            ("wrapped", "<tool_call>\n" + plain + "\n</tool_call>"),
        ):
            result = render(path, "complete", form=kind)
            prefix = render(path, "syntax", form=kind)
            self.assertEqual(result, body + "<|im_end|>")
            self.assertTrue(result.startswith(prefix))
            self.assertTrue(prefix.endswith("/workspace"))
            with self.assertRaises(ValueError):
                render('path"withquotes', "complete", form=kind)

    def test_development_only(self):
        report = check()
        self.assertEqual(report["7"]["matches"], {"plain": 14, "wrapped": 0})
        self.assertEqual(report["4"]["matches"], {"plain": 0, "wrapped": 13})
        selected = json.loads((FINAL / "preflight.json").read_text())
        for size, count in (("7", 15), ("4", 17)):
            records = selected[size]["test"]
            self.assertEqual({r["syntax"] for r in records}, {count})
            self.assertEqual(len({r["syntax_sha"] for r in records}), 1)
            self.assertTrue(all(r["prefix_matches"] for r in records))

    def test_low_margin(self):
        rows = list(
            map(json.loads, (HERE / "actions-dev-4.jsonl").read_text().splitlines())
        )
        actual = {r["key"]: r["token_sha"] for r in rows if r["method"] == "serial"}
        blocks = [r for r in rows if r["method"] == "complete" and r["block"]["match"]]
        self.assertEqual(len(blocks), 14)
        small = [r for r in blocks if not r["block"]["accepted"]]
        self.assertEqual([r["block"]["gap"] for r in small], [0.25] * 3)
        self.assertEqual(sum(r["proposal_sha"] != actual[r["key"]] for r in small), 1)
        self.assertTrue(all(actual[r["key"]] == r["token_sha"] for r in blocks))


if __name__ == "__main__":
    unittest.main()
