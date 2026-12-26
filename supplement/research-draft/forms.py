"""Select an inert serialization for the proposed action using development only."""

import argparse
import json
from functools import partial
from pathlib import Path

import dialog

HERE = Path(__file__).resolve().parent
FINAL = HERE / "final"
PLAIN = '{"name": "run_python", "arguments": {"path": "'
END = '"}}<|im_end|>'
ORIGINAL = dialog.candidate


def render(path, variant, *, form):
    if form == "wrapped":
        return ORIGINAL(path, variant)
    if dialog.NAME.fullmatch(path) is None or form != "plain":
        raise ValueError("Unknown path or form")
    if variant == "syntax":
        return PLAIN + "/workspace"
    if variant == "complete":
        return PLAIN + path + END
    raise ValueError("Unknown proposal")


def decision(size, old, new):
    records = (HERE / f"actions-dev-{size}.jsonl").read_text().splitlines()
    replies = {r["key"]: r for r in map(json.loads, records) if r["method"] == "serial"}
    assert len(replies) == 24
    counts = {}
    for form, info in (("wrapped", old), ("plain", new)):
        counts[form] = sum(
            replies[m["key"]]["token_sha"] == m["draft_sha"] for m in info["dev"]
        )
    selected = "plain" if counts["plain"] > counts["wrapped"] else "wrapped"
    for split, expected in (("dev", 24), ("test", 192)):
        assert len(old[split]) == len(new[split]) == expected
        for a, b in zip(old[split], new[split], strict=True):
            assert all(a[f] == b[f] for f in ("key", "input", "prompt_sha"))
            assert a["prefix_matches"] and b["prefix_matches"]
    return {"matches": counts, "selected": selected}


def create(root, packets):
    pilot = json.loads((HERE / "preflight.json").read_text())
    prepared, choices, unwrapped = {}, {}, {}
    # Reuse the pilot preflight and swap just its candidate serializer.
    dialog.candidate = partial(render, form="plain")
    try:
        for size, name in (("7", "model"), ("4", "model2")):
            plain = dialog.preflight(root / name, packets)
            report = decision(size, pilot[size], plain)
            choices[size] = report
            unwrapped[size] = plain
            prepared[size] = plain if report["selected"] == "plain" else pilot[size]
    finally:
        dialog.candidate = ORIGINAL
    FINAL.mkdir(exist_ok=True)
    for name, data in (
        ("preflight.json", prepared),
        ("forms.json", choices),
        ("plain.json", unwrapped),
    ):
        with (FINAL / name).open("x") as output:
            print(json.dumps(data, indent=2, sort_keys=True), file=output)
    print(choices)


def check():
    initial = json.loads((HERE / "preflight.json").read_text())
    new = json.loads((FINAL / "plain.json").read_text())
    chosen = json.loads((FINAL / "preflight.json").read_text())
    report = json.loads((FINAL / "forms.json").read_text())
    for size in ("7", "4"):
        d = decision(size, initial[size], new[size])
        assert d == report[size]
        assert chosen[size] == (
            new[size] if d["selected"] == "plain" else initial[size]
        )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("models", type=Path)
    p.add_argument("packets", type=Path)
    a = p.parse_args()
    create(a.models, a.packets)
