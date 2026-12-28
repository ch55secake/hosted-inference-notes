"""Generate the standalone offline results viewer. No external assets or dependencies."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UI = ROOT / "viewer"
DATA = ROOT / "results"


def read(name):
    return json.loads((DATA / (name + ".json")).read_bytes())


def data():
    summary = read("tables")
    r = summary["repairs"]
    items = r["cases"]
    for key, case in read("panel").items():
        items[key].update(
            scores=case["observations"],
            native=case["native"],
            targets=case["targets"],
            plan=case["plan_bytes"],
        )
    field = read("runs")
    counts = {
        k: dict(n=v["scope"]["decisions"], sessions=v["scope"]["sessions"], native=v["native"])
        for k, v in field.items()
    }
    totals = summary["client"]
    for key, value in totals.items():
        if key == "all":
            continue
        for row in value.values():
            n = row.pop("runs")
            assert all(z % n == 0 for z in row.values())
            for k in row:
                row[k] //= n
    return dict(
        cases=items,
        methods=r["methods"],
        cost=r["cost"],
        wire=totals,
        scope=counts,
        field=summary["field"]["open"],
        edits=summary["placement"]["data"],
        large=read("field_placement")["reserved"]["shown"],
        opening=summary["opening"],
        cross=summary["crossover"],
        p06=read("proposal_placement")["P06"],
        issued=summary["issued"]["arms"]["pooled"],
    )


def render():
    page = (UI / "page.html").read_text()
    assets = {
        "@STYLE@": (UI / "style.css").read_text(),
        "@SCRIPT@": (UI / "app.js").read_text(),
        "@DATA@": json.dumps(data(), sort_keys=True, separators=(",", ":")).replace("<", "\\u003c"),
    }
    for k, v in assets.items():
        assert page.count(k) == 1 and "</script" not in v.lower()
        page = page.replace(k, v)
    return page


if __name__ == "__main__":
    print(render(), end="")
