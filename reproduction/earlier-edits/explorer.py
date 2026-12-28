"""Build one offline document from the recorded measurements and chart templates."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from report import ARMS, EXTERNAL, GATES, POLICIES, SCENES, checked


def traces(name, report):
    groups = {}
    for line in (ROOT / "outcomes" / (name + ".jsonl")).read_bytes().splitlines():
        r = json.loads(line)
        key = f"{r['lib']}_{r['case']}_{r['gap_ms']}"
        if key not in report["cells"]:
            continue
        (job,) = r["trace"]
        assert job["used"] and r["used"] == r["expected"]
        block = groups.setdefault(key, {}).setdefault(r["block"], {})
        assert r["mode"] not in block
        block[r["mode"]] = [
            r["interval_us"],
            r["first_us"],
            r["last_us"],
            job["begin_us"],
            job["end_us"],
        ]
    assert groups.keys() == report["cells"].keys()
    for key, g in groups.items():
        assert sorted(g) == list(range(report["cells"][key]["n"]))
        for old, method in [("final", "gain"), ("post", "vs_post")]:
            assert (
                sum(b[old][0] - b["early"][0] for b in g.values())
                == report["cells"][key][method]["interval_us"]["sum"]
            )
    return {k: [v[i] for i in sorted(v)] for k, v in groups.items()}


def build():
    d = checked()
    for name in ("development", "external", "audit"):
        del d[name]
    d["paired"] = d["paired"]["test"]
    d["systems"] = ARMS | EXTERNAL
    d.update(policies=POLICIES, scenes=SCENES, gates=GATES)
    d["runs"] = []
    for source, report in [("wire", "timing"), ("replication", "repeat_timing")]:
        q = d.pop(report)
        d["runs"].append(q | dict(blocks=traces(source, q)))
    src = ROOT / "viewer"
    doc = (src / "page.html").read_text(encoding="utf8")
    data = json.dumps(
        d, ensure_ascii=True, sort_keys=False, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")
    for k, value in [
        ("/*STYLE*/", (src / "style.css").read_text(encoding="utf8")),
        ("/*APP*/", (src / "app.js").read_text(encoding="utf8")),
        ("__NUMBERS__", data),
    ]:
        assert doc.count(k) == 1 and "</script" not in value.lower()
        doc = doc.replace(k, value.rstrip())
    return doc


if __name__ == "__main__":
    sys.stdout.buffer.write(build().encode())
