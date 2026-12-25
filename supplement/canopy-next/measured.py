"""Whole-PR measurements and launch-order sensitivity; reads only reviews.jsonl."""
from itertools import permutations
import json
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent


def corpus():
    return [json.loads(line) for line in (HERE / "reviews.jsonl").read_text().splitlines()]


def q(xs, p):
    a = sorted(xs)
    return a[round((len(a) - 1) * p)]


def rollup(rows, profile):
    total = sum(r["core"] for r in rows) * 3
    z = [(r, v) for r in rows for v in r["reviews"][profile]]
    assert len(z) == 3 * len(rows)
    tp = sum(len(v[6]) for _, v in z)
    fp = sum(v[7] for _, v in z)
    gen = [v[1] for _, v in z]
    seconds = [v[4] for _, v in z]
    per = [v[1] / len(r["diffs"]) for r, v in z]
    good = lambda r, v: len(v[6]) == r["core"] and v[7] == 0
    complete = sum(len(v[6]) == r["core"] for r, v in z)
    strict = sum(good(r, v) for r, v in z)
    cover3 = sum(len(set().union(*(v[6] for v in r["reviews"][profile]))) for r in rows)
    # Hypothetical perfect verifier, tries in published order. Failures count
    # against both total time and spend. No penalty for detecting a failure.
    elapsed = price = hits = 0
    for r in rows:
        for v in r["reviews"][profile]:
            elapsed += v[4]
            price += v[8]
            if good(r, v):
                hits += 1
                break
    return dict(n=len(z), complete=complete, strict=strict, tp=tp, fp=fp, recall=tp/total,
                coverage_if_union=cover3/(total/3), precision=tp/(tp+fp),
                retries=sum(v[3]-1 for _, v in z),
                usd_uncached_list=sum(v[8] for _, v in z), summed_seconds=sum(seconds),
                median_s=median(seconds), p90_s=q(seconds, .9),
                output_p50=median(gen), output_p90=q(gen, .9),
                output_per_file=sum(gen)/sum(len(r["diffs"]) for r, _ in z),
                per_PR_div_files=[q(per, p) for p in (.1, .5, .9)],
                reasoning_fraction=sum(v[2] for _, v in z)/sum(gen),
                strict_oracle_3=dict(solved=hits, usd=price, seconds=elapsed))


def stagger(rows, profile):
    # Keep the same 3 original, independent answers and service times. Exclude
    # triples with ambiguous signalling, prompt size changes or billed retries.
    groups = [r for r in rows if len({a[0] for a in r["reviews"][profile]}) == 1 and
              all(a[5] > 0 and a[3] == 1 for a in r["reviews"][profile])]
    data = {}
    for kind in ["8s", "all_at_8s", "full", "start", "zero", "start_half_prefill", "prewarm"]:
        finish, first, prices, reads, full, by15 = [], [], [], [], [], []
        for r in groups:
            for lead, x, y in permutations(r["reviews"][profile]):
                gate = lead[5]
                waits = {"8s": [0, 8, 16], "all_at_8s": [0, 8, 8],
                         "full": [0, lead[4], lead[4]], "zero": [0, 0, 0],
                         "prewarm": [gate, gate, gate]}.get(kind, [0, gate, gate])
                price = lead[0] * 2.5 / 1e6 if kind == "prewarm" else 0.
                ends = []
                for i, v in enumerate([lead, x, y]):
                    hit = waits[i] >= gate
                    # Counterfactual 5-minute Claude 5.5 cache pricing. Assume
                    # the whole input matches. The logged runs had no cache hits.
                    price += (v[0] * (.1 if hit else 2 if kind == "zero" else 2.5) + v[1] * 10) / 1e6
                    reads.append(int(hit))
                    end = waits[i] + v[4]
                    if hit and kind == "start_half_prefill":
                        end -= .5 * v[5]
                    ends.append(end)
                finish.append(max(ends))
                found = [t for t, v in zip(ends, (lead, x, y)) if len(v[6]) == r["core"]]
                if found:
                    full.append(min(found))
                by15.append(len(set().union(*(v[6] for t, v in zip(ends, (lead, x, y)) if t <= 15))))
                success = [t for t, v in zip(ends, (lead, x, y)) if len(v[6]) == r["core"] and v[7] == 0]
                if success:
                    first.append(min(success))
                prices.append(price)
        data[kind] = dict(PRs=len(groups), strict_by_three=len(first)//6,
                          all_core_by_three=len(full)//6, p50_first_all_core_if_any=median(full),
                          core_fraction_returned_by_15s=sum(by15)/(6*sum(r["core"] for r in groups)),
                          mean_s=mean(finish), p50_s=median(finish), p90_s=q(finish, .9),
                          p50_first_strict_if_any=median(first) if first else None,
                          usd=sum(prices)/6, reads=sum(reads)/6)
    return data


def measured():
    rows = corpus()
    scores = {k: rollup(rows, k) for k in sorted(rows[0]["reviews"])}
    assert round(100*scores["sonnet-low"]["recall"], 1) == 71.5
    assert round(100*scores["sol-xhigh"]["recall"], 1) == 50.4
    ratios = [(sum(r["sizes"])+sum(r["diffs"]))/r["reviews"]["sol-xhigh"][0][0] for r in rows]
    placed = [(i, n) for r in rows for z in r["reviews"].values() for v in z for i, n in v[-1]]
    return dict(PRs=len(rows), files=sum(len(r["diffs"]) for r in rows),
                core=sum(r["core"] for r in rows),
                source=sum(sum(r["sizes"]) for r in rows), diff=sum(sum(r["diffs"]) for r in rows),
                prompt_med_abs_err=median(abs(r-1) for r in ratios),
                unplaced_char_mass=sum(n for i, n in placed if i == -1)/sum(n for i, n in placed),
                scores=scores, gate={m: stagger(rows, m) for m in ["sonnet-low", "sonnet-xhigh"]})


if __name__ == "__main__":
    r = measured()
    for k, a in r["scores"].items():
        print(k, "out/file", round(a["output_per_file"]), "median s", round(a["median_s"], 1),
              "complete", a["complete"], "strict", a["strict"], "by three", a["strict_oracle_3"]["solved"])
    for k, a in r["gate"]["sonnet-low"].items():
        print(k, a)
    (HERE / "measured.json").write_text(json.dumps(r, indent=2) + "\n")
