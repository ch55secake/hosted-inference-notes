"""Check only timing and prompt identity for the separate CUDA pilot."""

import json
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
RANKING = HERE.parent / "research-ranking"
sys.path.insert(0, str(RANKING))
from views import order


def main():
    device = json.loads((HERE / "pilot-device.json").read_text())
    model = HERE.parent / "research-address" / "model.sha256"
    assert device["size"] == "7"
    assert device["snapshot"] == sha256(model.read_bytes()).hexdigest()
    pilot = json.loads((HERE / "pilot-times.json").read_text())
    cases = json.loads((RANKING / "preflight.json").read_text())["cases"]
    schedule = [(q, m) for q in cases[:2] for m in order(q["key"])]
    assert len(pilot) == len(schedule) == 8
    for item, (case, method) in zip(pilot, schedule, strict=True):
        assert set(item) == {"key", "mode", "input", "output", "prompt_sha", "ms"}
        assert item["key"] == case["key"] and item["mode"] == method
        assert all(item[k] == v for k, v in case["arms"][method].items())
        assert 1 <= item["output"] <= (1 if method.endswith("scores") else 32)
        assert item["ms"] > 0
    print(
        f"{len(pilot)} CUDA pilot requests, {sum(i['ms'] for i in pilot) / 1000:.3f} s"
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    main()
