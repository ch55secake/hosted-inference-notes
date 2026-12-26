# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5", "tiktoken==0.14.0"]
# ///
"""Synthetic interaction, ledger and display tests. No external data is used."""

import json
import unittest

from gutters import repad, unpad
from lineview import lines, show
from qwen import Turn, price
from replay import HEADER, match_range, note, numbered_response, payload, recover, score
from snapshots import source_url


class UnitCount:
    """All harness inputs cost their character count, one token per character."""

    prompt_tail = 11

    def obs(self, output):
        return len(output) + 2

    def turns(self, messages, verify):
        for i, msg in enumerate(messages):
            if msg["role"] == "assistant":
                text = json.dumps(msg["tool_calls"]) + (msg["content"] or "")
                yield Turn(
                    i,
                    self.obs(messages[i - 1]["content"]),
                    len(text),
                    len(text) + self.prompt_tail + 1,
                )


def dialogue(prose="", different=False, phantom=False):
    path = "/workspace/project/file.txt"

    def turn(pair, n, text=""):
        args = {"command": "view", "path": path}
        if pair:
            args["view_range"] = pair
        call = {
            "id": n,
            "function": {"name": "str_replace_editor", "arguments": json.dumps(args)},
        }
        return {"role": "assistant", "content": text, "tool_calls": [call]}

    def tool(text, n):
        return {
            "role": "tool",
            "name": "str_replace_editor",
            "content": text,
            "tool_call_id": n,
        }

    err = (
        "ERROR:\nInvalid @view_range@ parameter: [1, 8]. Its second element "
        "@8@ should be smaller than the number of lines in the file: @3@."
    ).replace("@", chr(96))
    body = numbered_response(path, 1, ["a", "b", "c"] + ([""] if phantom else []))
    return [
        {"role": "user", "content": "Task"},
        turn([1, 8], "a"),
        tool(err, "a"),
        turn(None if phantom else [2 if different else 1, 3], "b", prose),
        tool(body, "b"),
        {"role": "assistant", "content": "done", "tool_calls": []},
    ]


class ReplayTest(unittest.TestCase):
    def test_price(self):
        items = [Turn(1, 50, 6, 10), Turn(3, 80, 3, 7), Turn(5, 20, 2, 6)]
        # Prefixes (including header) have sizes 53,143,170.
        base = price(items, 3)
        self.assertEqual(
            (base.calls, base.output, base.fresh, base.cached), (3, 11, 170, 196)
        )
        self.assertEqual(base.units10(), 1700 + 196 + 440)
        compact = price(items, 3, {5: 25}, {3})
        self.assertEqual((compact.calls, compact.fresh, compact.cached), (2, 88, 53))

    def test_retry(self):
        exact = score(dialogue(), UnitCount())
        self.assertEqual(exact["b1024_matched"], 1)
        self.assertEqual(exact["b1024_literal"], 1)
        self.assertEqual(exact["b1024_calls"], 2)
        adjusted = score(dialogue(phantom=True), UnitCount())
        self.assertEqual(adjusted["b1024_matched"], 1)
        self.assertEqual(adjusted["b1024_literal"], 0)
        for message in (dialogue(prose="Keep me."), dialogue(different=True)):
            c = score(message, UnitCount())
            self.assertEqual(c["b1024_matched"], 0)
            self.assertEqual(c["b1024_unknown"], 1)
            self.assertEqual(c["b1024_calls"], 3)
        wrong_id = dialogue()
        wrong_id[2]["tool_call_id"] = "b"
        self.assertEqual(score(wrong_id, UnitCount())["overshoot"], 0)

    def test_payload(self):
        row = numbered_response("f", 1, ["a", "b"])
        self.assertEqual(payload(row, "f", 1, 2, False), row)
        self.assertIsNone(payload(row, "f", 1, 3, False))
        self.assertIsNone(payload(row, "g", 1, 2, False))
        self.assertIsNone(payload(row.replace(" 2", " 3"), "f", 1, 2, False))
        self.assertIsNone(
            payload(row.replace("b", "<response clipped>"), "f", 1, 2, False)
        )
        self.assertEqual(
            match_range({"view_range": [1, 8]}, dialogue()[2]["content"]), (1, 3)
        )
        self.assertIsNone(match_range({"view_range": [1, 9]}, dialogue()[2]["content"]))

    def test_authorized_snapshot(self):
        source = "one\ntwo\nthree\n"
        expected = note(3) + numbered_response("f", 2, ["two", "three"])
        self.assertEqual(
            recover(source, "f", 2, 10, "err", len, len(expected)), expected
        )
        self.assertEqual(
            recover(source, "f", 2, 10, "err", len, len(expected) - 1), "err"
        )
        for bounds in ((0, 10), (4, 100), (3, 2), (2, 3), (True, 4)):
            self.assertEqual(recover(source, "f", *bounds, "err", len), "err")
        self.assertEqual(recover("", "f", 1, 5, "err", len), "err")

    def test_wire_gutters(self):
        body = numbered_response(
            "f", 2, ["\tindented", " ", "€", "  5\t", "\u2028", ""]
        )
        short, count = unpad(body, "f")
        self.assertEqual(repad(short), body)
        self.assertEqual(count, 6)
        self.assertIsNone(unpad(body, "g"))
        self.assertIsNone(unpad(body.replace("     4\t", "     9\t"), "f"))
        self.assertIsNone(unpad(HEADER + "f:\n1\tabc\n", "f"))

    def test_production_notice_and_offset(self):
        notice = "^" * 250
        rows = [f"test-number-{i:05d}" for i in range(3000)]
        rows[8] = notice
        text = "\n".join(rows) + "\n"
        got = lines(show(text, start=43, wire_notice=notice))
        self.assertEqual(sum(entry.startswith("   ...\t") for entry in got), 1)
        for entry in got:
            key, source = entry.split("\t", 1)
            if key.strip() != "...":
                self.assertEqual(source, rows[int(key) - 43])
        self.assertEqual(got[-1], f"{3042:6}\t{rows[-1]}")

    def test_snapshot_paths(self):
        rev = "f" * 40
        example = "/workspace/g__r__0.1/lib/file name.py"
        url = source_url("g/r", rev, example)
        self.assertEqual(
            url, f"https://raw.githubusercontent.com/g/r/{rev}/lib/file%20name.py"
        )
        for bad in (example + "/..", "/foo", example.replace("g__r", "g__x")):
            self.assertIsNone(source_url("g/r", rev, bad))


if __name__ == "__main__":
    unittest.main()
