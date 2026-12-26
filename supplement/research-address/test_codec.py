"""Offline checks. See codec.md for the optional snapshot and SDK replays."""

import json
import os
import unittest
from hashlib import sha256
from pathlib import Path

from codec import _NOTICE, compact, expand

PATH = "/workspace/module.py"
HEADER = "Here's the result of running `cat -n` on /workspace/module.py:\n"


class CodecTests(unittest.TestCase):
    def pair(self, display, packed, **metadata):
        metadata.setdefault("path", PATH)
        self.assertEqual(compact(display, **metadata).encode(), packed.encode())
        self.assertEqual(expand(packed, **metadata).encode(), display.encode())

    def test_empty_blank_and_unterminated_source(self):
        self.pair(HEADER, HEADER)
        self.pair(HEADER + "     1\t\n", HEADER + "1\t\n")
        # Both "x" and "x\n" give the same final LF in a complete SDK view.
        self.pair(HEADER + "     1\tx\n", HEADER + "1\tx\n")
        self.pair(
            HEADER + "     1\t" + "x" * 16000 + "\n",
            HEADER + "1\t" + "x" * 16000 + "\n",
        )

    def test_path_and_source_are_opaque(self):
        path = "/src/a:\n     1\tpath\t: file `β`.py"
        header = f"Here's the result of running `cat -n` on {path}:\n"
        rows = [
            "    \t\t🐍 π\f\v\x85\u2028\u2029  ",
            "   ...\t" + _NOTICE,
            "     1\t\t" + HEADER[:-1],
            "2\tline\t",
        ]
        padded = "".join(f"{i:6}\t{s}\n" for i, s in enumerate(rows, 9))
        packed = "".join(f"{i}\t{s}\n" for i, s in enumerate(rows, 9))
        self.pair(header + padded, header + packed, path=path, start_line=9)

    def test_width_is_a_minimum(self):
        view = HEADER + "999999\ta\n1000000\tb\n"
        self.pair(view, view, start_line=999999)

    def test_join_at_lf_boundaries_and_duplicate_notice_in_source(self):
        first = "π" * 7874 + "\n"
        last = _NOTICE + "🐍" * (7873 - len(_NOTICE)) + "\n"
        self.pair(
            HEADER + f"    20\t{first}   ...\t{_NOTICE}\n1000002\t{last}",
            HEADER + f"20\t{first}...\t{_NOTICE}\n1000002\t{last}",
            start_line=20,
            clipped=True,
        )

    def test_join_can_be_first_last_or_only_row(self):
        # No omitted LF is required. A cut can lie inside one long line.
        for head, tail in [("", ""), ("a\n", ""), ("", "b\n"), ("a\n", "b\n")]:
            left = "x" * (7875 - len(head))
            right = "y" * (7875 if not tail else 7874 - len(tail))
            middle = left + _NOTICE + right + "\n"
            prefix = "1\ta\n" if head else ""
            suffix = f"{3 if head else 2}\tb\n" if tail else ""
            self.pair(
                HEADER
                + ("     " + prefix if head else "")
                + "   ...\t"
                + middle
                + ("     " + suffix if tail else ""),
                HEADER + prefix + "...\t" + middle + suffix,
            )

    def test_numbered_join_is_ambiguous(self):
        # A source file can contain precisely the old renderer's entire output
        # payload, including a literal notice at the cut. Only metadata decides.
        payload = "a" * 7875 + _NOTICE + "b" * 7874 + "\n"
        padded, packed = HEADER + "     1\t" + payload, HEADER + "1\t" + payload
        for fn, view in [(compact, padded), (expand, packed)]:
            with self.assertRaises(ValueError):
                fn(view, path=PATH)
            with self.assertRaises(ValueError):
                fn(view, path=PATH, clipped=True)
        self.pair(padded, packed, clipped=False)

    def test_bad_metadata_or_framing(self):
        good = HEADER + "     1\tx\n"
        for meta in [
            {"path": ""},
            {"path": "/different"},
            {"path": PATH, "start_line": 2},
            {"path": PATH, "start_line": 0},
            {"path": PATH, "start_line": True},
            {"path": PATH, "clipped": True},
            {"path": PATH, "clipped": 1},
        ]:
            with self.subTest(meta=meta), self.assertRaises(ValueError):
                compact(good, **meta)
        for view in [
            "",
            "NOTE: warning\n" + good,
            "1\tx\n",
            good[:-1],
            good + "\n",
            good + "message\n",
            good + "     1\ty\n",
            good + "     3\ty\n",
            HEADER + "     1\t" + "x" * 16001 + "\n",
        ]:
            with self.assertRaises(ValueError):
                compact(view, path=PATH)

    def test_reject_noncanonical_labels(self):
        for field in [
            "",
            "1",
            "     0",
            "    01",
            "    +1",
            "     ١",
            "     １",
            "      1",
            "1     ",
            "\u00a0    1",
            "   .. ",
            "   ...",
            "1" * 5000,
        ]:
            with self.assertRaises(ValueError):
                compact(HEADER + field + "\tx\n", path=PATH)
        for row in ["1 x", "     1\tx", "01\tx", "...\tx", "1\tx\n3\ty"]:
            with self.assertRaises(ValueError):
                expand(HEADER + row + "\n", path=PATH)

    def test_reject_bad_joins(self):
        middle = "x" * 7875 + _NOTICE + "\n"
        last = "y" * 7873 + "\n"
        good = HEADER + "   ...\t" + middle + "     3\t" + last
        for view in [
            good.replace(_NOTICE, "!" * len(_NOTICE)),
            good.replace("x" + _NOTICE, _NOTICE + "x"),
            good.replace("     3", "     1"),
            good.replace("     3", "   ..."),
            good.replace(last, "y\n"),
        ]:
            with self.assertRaises(ValueError):
                compact(view, path=PATH)
        with self.assertRaises(ValueError):
            compact(good, path=PATH, clipped=False)

    def saved_views(self):
        folder = Path(os.environ["OPENHANDS_AFTER"])
        records = json.loads(Path(__file__).with_name("after.json").read_bytes())
        self.assertEqual(len(records), 96)
        self.assertEqual(len({r["key"] for r in records}), 96)
        for record in records:
            raw = (folder / record["key"]).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), record["view_hash"])
            yield record["key"], raw.decode("utf-8")

    @unittest.skipUnless("OPENHANDS_AFTER" in os.environ, "supply saved editor views")
    def test_frozen_views(self):
        total_rows = total_bytes = saved = 0
        for _, display in self.saved_views():
            # Independently reproduce the frozen live.py rule for these fixtures.
            first, *rows = display.removesuffix("\n").split("\n")
            expected = first + "\n" + "".join(s.lstrip(" ") + "\n" for s in rows)
            self.pair(display, expected, clipped=True)
            total_rows += len(rows)
            total_bytes += len(display.encode())
            saved += len(display.encode()) - len(expected.encode())
        self.assertEqual((total_rows, total_bytes, saved), (43183, 1844423, 137723))

    @unittest.skipUnless("OPENHANDS_SOURCE" in os.environ, "supply source snapshots")
    def test_visible_addresses(self):
        folder = Path(os.environ["OPENHANDS_SOURCE"])
        files = json.loads(Path(__file__).with_name("files.json").read_bytes())["files"]
        hashes = {r["key"]: r["sha256"] for r in files}
        heads = tails = 0
        for key, display in self.saved_views():
            path = folder / key
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), hashes[key])
            # Match the SDK's universal-newline decoding. Count the tail backwards
            # from the snapshot end, independently of the patch's skipped LF count.
            src = path.read_text(encoding="utf-8").removesuffix("\n").split("\n")
            rows = display.removesuffix("\n").split("\n")[1:]
            (join,) = [i for i, row in enumerate(rows) if row.startswith("   ...\t")]
            heads += join
            tails += len(rows) - join - 1
            for i, row in enumerate(rows):
                if i != join:
                    n = i + 1 if i < join else len(src) - (len(rows) - i - 1)
                    self.assertEqual(row, f"{n:6}\t{src[n - 1]}")
        self.assertEqual((heads, tails), (22221, 20866))

    @unittest.skipUnless(os.getenv("OPENHANDS_SERIALIZER") == "1", "use pinned SDK")
    def test_serializer_boundary(self):
        from openhands.sdk.llm import message
        from openhands.sdk.utils import DEFAULT_TEXT_CONTENT_LIMIT
        from openhands.tools.file_editor import editor

        from render import VERSION

        self.assertEqual(
            sha256(Path(editor.__file__).read_bytes()).hexdigest(), VERSION["after"]
        )
        self.assertEqual(DEFAULT_TEXT_CONTENT_LIMIT, 50_000)
        ed = editor.FileEditor()

        def serialize(text):
            tool = message.Message(
                role="tool",
                name="file_editor",
                tool_call_id="view",
                content=[message.TextContent(text=text)],
            )
            options = {
                "cache_enabled": False,
                "vision_enabled": False,
                "function_calling_enabled": True,
                "send_reasoning_content": False,
            }
            flat = tool.to_chat_dict(**options, force_string_serializer=True)
            blocks = tool.to_chat_dict(**options, force_string_serializer=False)
            responses = tool.to_responses_dict(vision_enabled=False)
            self.assertEqual(flat["content"], blocks["content"][0]["text"])
            self.assertEqual(flat["content"], responses[0]["output"])
            return flat["content"]

        half = "π\n" * 3646
        original = ed._make_output(half + half, PATH)
        packed = compact(original, path=PATH)
        self.assertEqual(
            (len(original), len(packed), len(packed.encode())), (65691, 50000, 57292)
        )
        self.assertEqual(serialize(packed), packed)
        with self.assertLogs(message.logger, level="WARNING"):
            self.assertNotEqual(serialize(original), original)

        # One extra character crosses the limit. Both outputs have length
        # 50,000, so checking the length after serialization cannot detect loss.
        larger = ed._make_output("π" + half + half, PATH)
        oversized = compact(larger, path=PATH)
        self.assertEqual(len(oversized), 50001)
        with self.assertLogs(message.logger, level="WARNING"):
            cut = serialize(oversized)
        self.assertEqual(len(cut), 50000)
        with self.assertRaises(ValueError):
            expand(cut, path=PATH)

        # The same source in two ranges, retaining absolute line numbers.
        parts = []
        for start, source in [(1, "π" + half), (3647, half)]:
            view = ed._make_output(source, PATH, start)
            wire = compact(view, path=PATH, start_line=start)
            received = expand(serialize(wire), path=PATH, start_line=start)
            parts.append(received.removeprefix(HEADER))
        self.assertEqual(HEADER + "".join(parts), larger)


if __name__ == "__main__":
    unittest.main()
