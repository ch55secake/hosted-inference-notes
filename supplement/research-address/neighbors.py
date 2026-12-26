"""Literal neighborhoods at the intended and incorrectly addressed positions."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = HERE.parent / "research-toolrounds" / "snapshots.json"
MANIFEST = "4be93e28dcc2fdd9b7d0b898700e0818b1d7170628e7ffa22b00b7e9cab6fff4"
RADII = (0, 1, 2, 5, 10, 20)
SPAN = re.compile("[23]+")


def table(text):
    rows = text.split("\n")
    if rows[-1] == "":
        rows.pop()
    return rows


def encode(text, key):
    assert len(text) > 16_000 and "\r" not in text
    source = table(text)
    head, tail = text[:7875], text[-7875:]
    view = table(head + "..." + tail)
    seam = head.count("\n") + 1
    shift = len(source) - len(view)
    assert shift == text.count("\n", 7875, len(text) - 7875) >= 0
    info = ""
    if shift:
        visible = view[seam:]
        assert visible == source[seam + shift :]
        reached = source[seam : seam + len(visible)]
        info = "".join(
            str(2 * int(x == y) + int(bool(x.strip())))
            for x, y in zip(visible, reached, strict=True)
        )
        # Second derivation over direct source slices with no symbol arithmetic.
        for match in SPAN.finditer(info):
            i, j = seam + match.start(), seam + match.end()
            assert source[i:j] == source[i + shift : j + shift]
            if match.start():
                assert source[i - 1] != source[i + shift - 1]
            if match.end() < len(info):
                assert source[j] != source[j + shift]
    return [key, seam + 1, shift, info]


def rebuild(folder, dest):
    raw = (folder / "matches-all.jsonl").read_bytes()
    assert sha256(raw).hexdigest() == MANIFEST
    pins = json.loads(PINS.read_text())
    with dest.open("x") as stream:
        for line in raw.splitlines():
            r = json.loads(line)
            if r["split"] != "test":
                continue
            key = r["key"]
            assert re.fullmatch("[0-9a-f]{64}", key)
            original = (folder / "source" / key).read_bytes()
            assert sha256(original).hexdigest() == pins[key]
            source = original.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            assert len(source) == r["size"] and len(table(source)) == r["n"]
            print(json.dumps(encode(source, key), separators=(",", ":")), file=stream)


def sample(ledger, radius):
    width = 2 * radius + 1
    eligible = equal = eligible_nonblank = equal_nonblank = views = nonblank_views = (
        cases
    ) = 0
    for _, _, _, flags in ledger:
        if len(flags) < width:
            continue
        cases += 1
        centers = flags[radius : len(flags) - radius]
        eligible += len(centers)
        eligible_nonblank += centers.count("1") + centers.count("3")
        hits = nonempty = 0
        for span in SPAN.finditer(flags):
            n = span.end() - span.start()
            if n >= width:
                hits += n - 2 * radius
                nonempty += flags.count("3", span.start() + radius, span.end() - radius)
        direct = [
            i
            for i in range(radius, len(flags) - radius)
            if min(flags[i - radius : i + radius + 1]) >= "2"
        ]
        assert len(direct) == hits
        assert sum(flags[i] == "3" for i in direct) == nonempty
        equal += hits
        equal_nonblank += nonempty
        views += int(hits > 0)
        nonblank_views += int(nonempty > 0)
    return {
        "radius": radius,
        "width": width,
        "eligible": eligible,
        "equal": equal,
        "eligible_nonblank": eligible_nonblank,
        "equal_nonblank": equal_nonblank,
        "eligible_views": cases,
        "views": views,
        "nonblank_views": nonblank_views,
    }


def summary(ledger):
    assert len(ledger) == 1351
    spans = []
    for key, start, delta, flags in ledger:
        assert re.fullmatch("[0-9a-f]{64}", key)
        assert re.fullmatch("[0123]*", flags)
        assert start >= 2 and (delta > 0 or not flags)
        for s in SPAN.finditer(flags):
            spans.append(
                {
                    "width": s.end() - s.start(),
                    "nonblank": s[0].count("3"),
                    "key": key,
                    "label": start + s.start(),
                    "source": start + s.start() + delta,
                }
            )
    widths = [sample(ledger, k) for k in RADII]
    first = widths[0]
    assert (first["eligible"], first["equal"], first["eligible_views"]) == (
        287486,
        10212,
        1347,
    )
    return {
        "windows": widths,
        "whole_tails_equal": sum(bool(SPAN.fullmatch(s)) for *_, s in ledger),
        "longest": max(spans, key=lambda e: (e["width"], e["nonblank"])),
        "most_nonblank": max(spans, key=lambda e: (e["nonblank"], e["width"])),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    if not __debug__ or (args.source is None) != (args.write is None):
        parser.error("Enable assertions and supply both paths or neither")
    if args.source:
        rebuild(args.source, args.write)
    records = (args.write or HERE / "neighbors.jsonl").read_bytes().splitlines()
    print(json.dumps(summary(list(map(json.loads, records))), indent=2, sort_keys=True))
