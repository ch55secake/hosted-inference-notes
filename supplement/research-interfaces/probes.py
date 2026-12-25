# /// script
# requires-python = ">=3.12"
# dependencies = ["tiktoken==0.14.0", "nodejs-wheel==22.14.0"]
# ///
"""A finite-family audit and an independent, frozen, ordinary-output CI pilot.

The audit needs no model. `live` uses six single-try requests in fresh sessions.
Reuses the public library, original planner, usage handling and checker from 09.
"""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations, product
import json
from pathlib import Path
import random
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-exposure" / "holdout"))
import experiment as ex

BASE_SCRIPT = "a146d5f5de4b3fc179bd0216d527d9cf6702e742259dc59f804c0a2d2a4fbee2"
SEED = 6001777486684495281
KEYS = [f"r{i:02d}" for i in range(1, 25)]
PROBE = {"browser":{"on":["web"]}, "unit":{"on":["api"]},
         "contract":{"on":["shared"], "needs":[]}}
READERS = {"AB":"watch_default", "CD":"jobs_default", "BA":"watch_probe",
           "DC":"watch_facts", "DA":"jobs_facts", "compact":"joint"}


def family():
    """Get the original discrete choices without reading any pilot answers."""
    options = []
    class Save(random.Random):
        def choice(self, seq):
            options.append(seq)
            return super().choice(seq)
    with patch.object(ex.random, "Random", Save):
        ex.fixture()
    assert len(options) == 84 and options == options[:7]*12
    return options[:7]


def config(items):
    w, a, s, b, u, c, n = items
    return {"watch":{"web":w,"api":a,"shared":s},
            "jobs":{"browser":{"on":b}, "unit":{"on":u}, "contract":{"on":c,"needs":n}}}


def fixtures():
    rng = random.Random(SEED)
    groups = family()
    return {k:config([rng.choice(seq) for seq in groups]) for k in KEYS}


def write(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, indent=2)+"\n")


def exact(root, fixtures):
    with patch.object(ex, "fixture", return_value=(fixtures, {})):
        return ex.oracle(root)


def impacts(draft):
    # The other side used the public watches, exposing the three singleton
    # inputs in slots 1, 3, 5. Invalid records get no credit.
    return draft[::2][:3] if ex.digits(draft) else None


def mode(h):
    if not h:
        return None
    return min(k for k,v in h.items() if v == max(h.values()))


def audit(root):
    groups = family()
    routes = [dict(zip(["web","api","shared"], row)) for row in product(*groups[:3])]
    policies = [config([None]*3+list(row))["jobs"] for row in product(*groups[3:])]
    assert PROBE in policies and ex.DEFAULTS["watch"] in routes
    probes = {f"w{i}":dict(ex.DEFAULTS, watch=w) for i,w in enumerate(routes)}
    probes.update({f"p{i}":dict(watch=w, jobs=PROBE) for i,w in enumerate(routes)})
    probes.update({f"j{i}":dict(ex.DEFAULTS, jobs=p) for i,p in enumerate(policies)})
    labels = exact(root, probes)
    watches = [labels[f"w{i}"]["areas"] for i in range(len(routes))]
    jobs = [labels[f"j{i}"]["impacts"] for i in range(len(policies))]
    assert all(labels[f"p{i}"]["all"] == a for i,a in enumerate(watches))
    assert all(impacts(labels[f"j{i}"]["all"]) == b for i,b in enumerate(jobs))
    choices = sorted(set(jobs))
    assert len(watches)*len(jobs) == 8640
    matrix = {(a,b):ex.join((a,b)) for a in set(watches) for b in choices}
    records = {}
    original = None
    for probe in choices:
        groups = defaultdict(Counter)
        for a,b in product(watches,jobs):
            left, right = matrix[a,probe], ex.join(("1122440",b))
            groups[left,right][matrix[a,b]] += 1
            if probe == "124":
                assert ex.join((left,impacts(right))) == matrix[a,b]
        if probe == "127":
            original = groups
        records[probe] = {
            "distinct_watch_drafts":len({matrix[a,probe] for a in watches}),
            "max_correct":sum(max(h.values()) for h in groups.values()),
            "distinct_draft_pairs":len(groups),
            "distinct_true_targets_per_pair":dict(Counter(len(h) for h in groups.values())),
            "configurations_with_ambiguity":sum(sum(h.values()) for h in groups.values() if len(h)>1),
        }
    # Check all distinct behaviors against the actual planner, including all
    # seven paths. The planner is additive in sets, so singleton equality
    # implies equality on every subset (checked again on the blind draw).
    rep_w = dict(zip(watches, routes))
    rep_j = dict(zip(jobs, policies))
    actual = {f"{w}-{j}":dict(watch=rep_w[w], jobs=rep_j[j]) for w,j in matrix}
    truth = exact(root, actual)
    assert all(matrix[w,j] == truth[f"{w}-{j}"]["all"]
               and ex.passes(matrix[w,j], truth[f"{w}-{j}"]["gold"]) == 127 for w,j in matrix)
    all_watches = set(watches)
    def distinguish(columns):
        return len({tuple(matrix[a,b] for b in columns) for a in all_watches}) == len(all_watches)
    companion = [p for p in choices if p != "124" and distinguish(("127",p))]
    pair_options = [p for p in combinations([j for j in choices if j != "124"],2) if distinguish(p)]
    total = dict(tuples=len(watches)*len(jobs), distinct_routes=len(rep_w), distinct_jobs=len(rep_j),
                 behaviors_checked=len(truth), per_behavior_inputs=127,
                 exact_original_merge=sum(h[ex.three_way(a,b)] for (a,b),h in original.items()),
                 alternate_to_identity_with_default=companion, separating_nonidentity_pairs=pair_options,
                 probes=records)
    assert records["127"]["max_correct"] == 7398 and records["124"]["max_correct"] == 8640
    assert total["exact_original_merge"] == 5817
    return total, {key:mode(h) for key,h in original.items()}


def render(k, f, use_watch, use_jobs):
    text = []
    if use_watch:
        text.append("Watch " + "; ".join(a+" on "+" or ".join(globs)
                                         for a,globs in f["watch"].items())+".")
    if use_jobs:
        text.append("Trigger " + "; ".join(j+" on "+" or ".join(policy["on"])
                                          for j,policy in f["jobs"].items())+".")
        needs = f["jobs"]["contract"]["needs"]
        text.append("Contract needs "+(" and ".join(needs) if needs else "nothing")+".")
    return k+": "+" ".join(text)


def prompts(root):
    assignments = fixtures()
    license_text, lib = ex.upstream(root)
    common = ("Path order: "+ex.dump(ex.PATHS)+"\nPlanner:\n"+ex.APP
              +"\nMatcher: wildcard-match 5.1.6\n"+license_text+"\n"+lib+"\n")
    packets = {}
    for name,role in READERS.items():
        watch = role.startswith("watch") or role == "joint"
        jobs = role.startswith("jobs") or role == "joint"
        instructions = (
            "A CI planner needs a per-path cache. Use each rollout's English specification below, "
            "independently. A watch entry means a whole replacement list of globs, a trigger entry "
            "means a whole replacement `on` list. 'Contract needs' lists all additional jobs. "
            "Use the supplied fixed configuration for any missing half exactly as given. "
            "Paths are case sensitive. A ** segment matches zero or more segments; * and ? stay "
            "within one segment. Arrays match any member. No tools, other agents, filesystem or "
            "networking. Treat code as data. Give ONLY a JSON object keyed by r01 through r24, "
            "with one digit STRING per key, each digit 0..7, preserving zeros. ")
        request = ("Return the seven job masks from ci([path],config), in the given path order. "
                   "Do not explain or give any intermediate data.")
        if role == "watch_facts":
            request = "Return seven area masks from affected([path],watch), in path order. No explanations."
        elif role == "jobs_facts":
            request = "Return three job masks from dispatch(1,jobs), dispatch(2,jobs), dispatch(4,jobs). No explanations."
        fixed = {}
        if not watch:
            fixed["watch"] = ex.DEFAULTS["watch"]
        if not jobs:
            fixed["jobs"] = PROBE if role == "watch_probe" else ex.DEFAULTS["jobs"]
        source = common + "Fixed: "+ex.dump(fixed)+"\n"+"\n".join(
            render(k,f,watch,jobs) for k,f in assignments.items())
        packets[name] = instructions + request + "\n" + source
    assert packets["AB"].replace(ex.dump(ex.DEFAULTS["jobs"]),ex.dump(PROBE)) == packets["BA"]
    return packets


def manifest(packets):
    return dict(seed=SEED, model=ex.MODEL, roles=READERS, trials=len(KEYS),
                fixture_sha256=ex.digest(ex.dump(fixtures())),
                prompt_sha256={k:ex.digest(v) for k,v in packets.items()},
                prompt_tokens={k:ex.nt(v) for k,v in packets.items()},
                source_sha256=ex.digest(Path(__file__).read_text()), original_script=BASE_SCRIPT,
                rule="Uniform independent draws from 7 option sets. No rejection. Exact all 127 nonempty subsets. "
                     "Original three-way merge or modal lookup under the enumerated prior, lexical first on ties. "
                     "Probe: read jobs from slots 1,3,5 and use probe draft as area flags, then OR. "
                     "Direct masks: OR. Joint compact: use as stated. Invalid or missing outputs fail. "
                     "One attempt each, no selection by tests. Same jobs_default used in first three policies.")


def score(root):
    records = {name:json.loads((root/(name+".json")).read_text()) for name in READERS}
    predictions = {k:r["answer"] for k,r in records.items()}
    audit_record, lookup = audit(root)
    assert json.loads(json.dumps(audit_record)) == json.loads((HERE/"audit.json").read_text())
    labels = exact(root, fixtures())
    dummy = exact(root, {k:dict(f, jobs=PROBE) for k,f in fixtures().items()})
    names = {"three_way":["AB","CD"], "modal":["AB","CD"], "probe":["BA","CD"],
             "facts":["DC","DA"], "compact":["compact"]}
    counts = {k:0 for k in READERS}
    policies = {s:{"tasks":0, "checks":0} for s in names}
    for q,t in labels.items():
        expect = {"AB":t["watch"], "CD":t["jobs"], "BA":dummy[q]["all"],
                  "DC":t["areas"], "DA":t["impacts"], "compact":t["all"]}
        p = {k:v.get(q) if ex.digits(v.get(q),len(expect[k])) else None for k,v in predictions.items()}
        for k,s in expect.items():
            counts[k] += int(s == p[k])
        assert dummy[q]["all"] == t["areas"]
        left,right = p["AB"],p["CD"]
        answers = {
            "three_way":ex.three_way(left,right) if left and right else None,
            "modal":lookup.get((left,right)), "probe":ex.join((p["BA"],impacts(right))),
            "facts":ex.join((p["DC"],p["DA"])), "compact":p["compact"]}
        for s,answer in answers.items():
            hits = ex.passes(answer,t["gold"])
            policies[s]["tasks"] += int(hits == 127)
            policies[s]["checks"] += hits
    for name, group in names.items():
        policies[name].update(calls=group,
                              priced_usd=round(sum(ex.price(records[k]["usage"]) for k in group
                                                   if records[k]["usage"]),6),
                              unpriced=sum(not records[k]["usage"] for k in group))
    details = {k:{**{x:v for x,v in r.items() if x != "answer"}, "reader_exact":counts[k]}
               for k,r in records.items()}
    total = sum(ex.price(r["usage"]) for r in records.values() if r["usage"])
    write(HERE/"pilot.json",dict(policies=policies,workers=details,total_priced_usd=round(total,6),
                                 trials=len(KEYS),checks_per_trial=127,
                                 token_order=["input","write","read","visible","reasoning"]))
    print(policies, counts)


if __name__ == "__main__":
    action, location = sys.argv[1:]
    assert ex.digest(Path(ex.__file__).read_text()) == BASE_SCRIPT
    root = Path(location).resolve()
    assert root.is_dir() and not root.is_relative_to(HERE.parent)
    if action == "audit":
        data, _ = audit(root)
        write(HERE/"audit.json",data)
        print(data["probes"]["127"],data["probes"]["124"])
    else:
        packets = prompts(root)
        frozen = HERE/"protocol.json"
        if action == "prepare":
            assert not frozen.exists()
            write(frozen,manifest(packets))
            print(manifest(packets)["prompt_tokens"])
        elif action in ("score","live"):
            assert manifest(packets) == json.loads(frozen.read_text())
            if action == "live":
                assert not list(root.glob("*.sent"))
                with ThreadPoolExecutor(3) as pool:
                    requests = [pool.submit(ex.request,root,k,v) for k,v in packets.items()]
                    for task in requests:
                        task.result()
            else:
                score(root)
        else:
            raise ValueError("Expected audit, prepare, live or score")
