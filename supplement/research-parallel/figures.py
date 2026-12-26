"""Reconstruct the exact numerical tables and interval plot in the standalone TeX."""

import argparse
import json

from counter import HERE, PREDICTORS, SYSTEMS

PAPER = HERE.parent / "literal-paper/33-literal-writes.tex"
NAMES = ("Sonnet", "Opus", "Astra")


def row(label, *fields):
    return " & ".join((label, *fields)) + r" \\"


def ratio(a, b):
    return f"{a:,}/{b:,}" if b else "---"


def tables(held, cells):
    out = {k: [] for k in ("primary", "sensitivity", "memo")}
    for model, name in zip(SYSTEMS, NAMES, strict=True):
        result = held["models"][model]["strict"]
        s = result["totals"]
        u = result["coverage"]["extra_per_100_tools"]
        numbers = [
            f"{s[k]:,}" for k in ("trials", "shell", "tools", "direct", "body_hits")
        ]
        a, b = u["interval95"]
        out["primary"].append(
            row(name, *numbers, f"{u['value']:.2f} [{a:.2f}, {b:.2f}]")
        )
        out["sensitivity"].append(
            row(
                name,
                ratio(s["direct_trials"], s["trials"]),
                ratio(result["tasks_with_direct"], result["task_count_with_tools"]),
                *(f"{s[k]:,}" for k in ("unflagged", "small", "extended")),
                f"{result['mean_direct_per_trial']:.2f}",
            )
        )
    for k, name in zip(
        PREDICTORS, ("Earlier step", "Earlier trial", "Agreement"), strict=True
    ):
        values = []
        for model in SYSTEMS[:2]:
            s = held["models"][model]["strict"]["totals"]
            group = [v["strict"] for v in cells if v["model"] == model]
            n = sum(v.get(k, 0) > 0 for v in group)
            d = sum(v.get(k + "_different", 0) > 0 for v in group)
            values.extend((ratio(s[k + "_different"], s[k]), ratio(d, n)))
        out["memo"].append(row(name, *values))
    return out


def plot(timing):
    out = []

    def put(x, y, value):
        out.append(rf"\put({x:.2f},{y:.2f})" + "{" + value + "}")

    def label(x, y, value, anchor=""):
        side = f"[{anchor}]" if anchor else ""
        put(x, y, r"\makebox(0,0)" + side + "{" + value + "}")

    def coord(t):
        return 184 + 38 * t

    label(0, 123, r"\textbf{Bytes}", "l")
    label(184, 123, r"\textbf{Paired time saved (ms)}")
    label(323, 123, r"\textbf{Median}")
    label(376, 123, r"\textbf{Wins}")
    for i in range(-3, 4):
        x = coord(i)
        label(x, 0, f"\u0024{i}\u0024")
        put(x, 8, r"\line(0,1){4}")
    put(coord(-3), 12, r"\line(1,0){228}")
    out.append(r"\multiput(184,12)(0,4){26}{\line(0,1){1.5}}")
    for i, k in enumerate(sorted(timing["summary"], key=int)):
        v = timing["summary"][k]
        a, t, b = (v[f] / 1e6 for f in ("p10_ns", "median_reduction_ns", "p90_ns"))
        y = 103 - i * 19
        label(40, y, f"{int(k):,}", "r")
        put(coord(a), y, r"\line(1,0)" + f"{{{coord(b) - coord(a):.2f}}}")
        for x in (coord(a), coord(b)):
            put(x, y - 2.5, r"\line(0,1){5}")
        put(coord(t), y, r"\circle*{4.8}")
        label(323, y, f"\u0024{t:.2f}\u0024")
        label(376, y, f"{v['pairs_faster']}/40")
    return out


def check(paper=PAPER, write=False):
    held = json.loads((HERE / "test.json").read_bytes())
    cells = list(map(json.loads, (HERE / "test.jsonl").read_bytes().splitlines()))
    timing = json.loads((HERE / "timing.json").read_bytes())
    blocks = tables(held, cells)
    blocks["timing"] = plot(timing)
    text = paper.read_text()
    for key, lines in blocks.items():
        start = f"% BEGIN {key}\n"
        finish = f"% END {key}\n"
        assert text.count(start) == text.count(finish) == 1
        head, rest = text.split(start)
        _, tail = rest.split(finish)
        text = head + start + "\n".join(lines) + "\n" + finish + tail
    if write:
        paper.write_text(text)
    else:
        assert text == paper.read_text()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    check(write=args.write)
