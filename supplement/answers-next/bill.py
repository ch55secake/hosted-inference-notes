"""Reproduce paper 07's per-resolution and shared-cost calculations offline."""
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def bill(base, enhanced, hourly, graph_per_task=0.0):
    def variable(r):
        return ((.15*r["input"] + .60*r["output"])/1e6 + hourly*r["tests"]/3600
                + graph_per_task*r["graph_calls"])

    n = base["n"]
    assert n == enhanced["n"]
    a = variable(base)
    b = variable(enhanced)
    f = enhanced["solved"]/base["solved"]
    return dict(first=a, enhanced=b, ratio=b/(a*f), shared_break_even=(b-f*a)/(n*(f-1)),
                marginal=(b-a)/(enhanced["solved"]-base["solved"]))


if __name__ == "__main__":
    evidence = json.loads((HERE/"evidence.json").read_text())["flash"]
    partial = json.loads((HERE/"paired.json").read_text())["partial"]["scores"]
    for name in ("S", "S>B", "S>W", "S+B", "S+W"):
        r = partial[name]
        print(name, r["passed"], "passes,", round(100*r["cold_usd"]/r["passed"], 4), "cents/pass")
    policies = {"O": evidence["O"] | {"graph_calls": 0},
                "G": evidence["G"] | {"graph_calls": evidence["G"]["n"]},
                **evidence["after_empty"]}
    for hourly in (0, 1, 2, 3, 4, 5):
        r = bill(policies["O"], policies["G"], hourly)
        print(hourly, "USD/hour:", {k: round(v, 6) for k, v in r.items()})
    for a, b in (("O","O>G"), ("O>G","G"), ("O>G","G>O"), ("G","G>O")):
        r = bill(policies[a], policies[b], 0)
        print(a, "vs", b, round(100*r["shared_break_even"], 4), "shared cents/task at parity")
    cap = evidence["max_marginal_rate"] * (evidence["G"]["input"] - evidence["O"]["input"]) / 411
    print("Mean extra input tokens at model-only break-even:", round(cap))
