"""Generate tables from the public study outputs. No host calls or grading."""
import json
from pathlib import Path

import cases
from analyze import ARMS

ROOT = Path(__file__).resolve().parent
LABEL = {"plain":"Ordinary", "search":"Search", "path":"Paths"}
TITLES = dict(fill="Word splitting", width="Nested layout", tiny="Small products",
              mean="Negative input", power="Reflected power", delimiter="Space delimiter",
              blank="Valueless option", action="Unknown action", align="Colored help",
              suppress="Missing default", closure="Empty closure", slots="Slots without init",
              flags="Flag labels", wrapped="Decorated method", equality="Callable equality",
              binding="Positional arguments", type="Class unwrapping", dispatch="Generic method")


def view(data, summary, locations):
    rows = data["trials"]
    result = []
    for a in ARMS:
        t = summary["totals"][a]
        result.append(f"{LABEL[a]} & {t['first']} & {t['solved']} & {t['reads']} & "
                      f"{t['interactions']} & {t['per_solve']:.2f} & "
                      f"{t['response_bytes']/1024:.1f} " + r"\\")
    yield "TOTALS", result
    details = []
    for k, case in cases.CASES.items():
        scores = []
        for a in ARMS:
            row, = [r for r in rows if r["task"] == k and r["arm"] == a]
            value = str(row["reads"])
            if not row["solved"]:
                value = r"\textit{" + value + r"}$^{\times}$"
            if row["rejected"]:
                value += r"$^{*}$"
            scores.append(value)
        exposed = "".join(LABEL[a][:1] if locations[k][a]["one"] else "-" for a in ARMS)
        details.append(f"{case['issue']} & {TITLES[k]} & "
                       + ("E" if locations[k]["plain"]["visible"] else "R")
                       + r" & \texttt{" + exposed + "} & " + " & ".join(scores) + r" \\")
    yield "DETAILS", details


def blocks():
    def value(name):
        return json.loads((ROOT / (name + ".json")).read_text())
    for name, rows in view(value("outcomes"), value("summary"), value("locations")):
        yield name, "\n".join([f"% BEGIN {name}", *rows, f"% END {name}"])


if __name__ == "__main__":
    for _, table in blocks():
        print(table)
