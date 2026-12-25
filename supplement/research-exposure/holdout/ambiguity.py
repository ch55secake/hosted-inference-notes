# /// script
# requires-python = ">=3.12"
# dependencies = ["tiktoken==0.14.0", "nodejs-wheel==22.14.0"]
# ///
"""Retrospective audit: how many different answers fit two perfect partial drafts?

No additional workers. Does not change the frozen benchmark or select an answer.
"""
from collections import defaultdict
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
import experiment as ex


class Options(ex.random.Random):
    """Record the generator's finite choices, preserving its original draws."""
    choices_seen = []

    def choice(self, options):
        self.choices_seen.append(options)
        return super().choice(options)


def run(root):
    with patch.object(ex.random, "Random", Options):
        actual, allocation = ex.fixture()
    groups = Options.choices_seen
    assert len(groups) == 7*12 and groups == groups[:7]*12
    # Vary one module at a time; evaluate these modules with the same pinned
    # library. All joint tables follow by exact union of per-area effects.
    routes = [{"web": w, "api": a, "shared": s} for w, a, s in product(*groups[:3])]
    jobs = [{"browser": {"on": b}, "unit": {"on": u}, "contract": {"on": c, "needs": n}}
            for b, u, c, n in product(*groups[3:7])]
    assert all(t["watch"] in routes and t["jobs"] in jobs for t in actual.values())
    probes = {f"r{i}": dict(ex.DEFAULTS, watch=route) for i, route in enumerate(routes)}
    probes.update({f"j{i}": dict(ex.DEFAULTS, jobs=plan) for i, plan in enumerate(jobs)})
    with patch.object(ex, "fixture", return_value=(probes, {})):
        values = ex.oracle(root)
    space = defaultdict(set)
    for i, j in product(range(len(routes)), range(len(jobs))):
        x, y = values[f"r{i}"], values[f"j{j}"]
        space[x["all"], y["all"]].add(ex.join((x["areas"], y["impacts"])))
    ref = ex.oracle(root)
    count = {}
    for key, v in ref.items():
        answers = space[v["watch"], v["jobs"]]
        assert v["all"] in answers
        count[key] = len(answers)
    split = [q for q in count if allocation[q] in ("AD", "CB")]
    # Minimal witness: remove the web subscription to contracts in t02. Both
    # resulting policies occur in the original finite configuration space.
    old = actual["t02"]
    altered = dict(old, watch=dict(old["watch"], web=["web/**/*.tsx"]))
    assert altered["watch"] in routes and altered != old
    with patch.object(ex, "fixture", return_value=({"alternate": altered}, {})):
        other = ex.oracle(root)["alternate"]
    assert all(ref["t02"][s] == other[s] for s in ("watch", "jobs"))
    diff = [p for p, x, y in zip(ex.PATHS, ref["t02"]["all"], other["all"]) if x != y]
    assert diff == ["contracts/order.json"]
    result = dict(retrospective=True, combinations=len(routes)*len(jobs), draft_pairs=len(space),
                  unique_joint_answer_pairs=sum(len(v) == 1 for v in space.values()),
                  ambiguous_tasks=sum(v > 1 for v in count.values()),
                  ambiguous_initially_split=sum(count[q] > 1 for q in split),
                  possible_answers_per_task=count, example_changed_path=diff[0])
    (ex.HERE/"ambiguity.json").write_text(json.dumps(result, indent=2)+"\n")
    print(result)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
