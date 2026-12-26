"""Data checks use only this directory and paper 37. See README.md for replay."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile
from hashlib import sha256, sha1

from shared import get, ROOT, PRIOR, text_sha
import effect
import score
import trial


def verify_files():
    for name in ("frozen.sha256","prior.sha256","adapters.sha256","SHA256SUMS"):
        manifest = ROOT / name
        paths = set()
        for row in manifest.read_text().splitlines():
            expected, filename = row.split(maxsplit=1)
            target = (ROOT/filename).resolve()
            base = PRIOR if name in ("prior.sha256","adapters.sha256") else ROOT
            assert target.parent == base and target not in paths, target
            assert text_sha(target) == expected, target
            paths.add(target)
        if name == "SHA256SUMS":
            assert paths == {p for p in ROOT.iterdir() if p.is_file() and p!=manifest
                             and not p.name.startswith(".")}
    modules = get("modules.json")
    with ZipFile(ROOT/"modules.zip") as z:
        assert sorted(z.namelist()) == sorted(modules)
        assert z.read("LICENSE.txt") == (PRIOR/"PSF-LICENSE.txt").read_bytes()
        for file, digest in modules.items():
            raw = z.read(file)
            assert sha256(raw).hexdigest() == digest
            tag = f"blob {len(raw)}\0".encode()
            assert sha1(tag+raw).hexdigest() == get("upstream.json")["files"][file]


def verify_design():
    assert len(trial.NEW)==16 and len(trial.REPEAT)==18 and len(trial.ALL)==34
    assert Counter(v["mode"] for v in trial.NEW.values()) == {"forward":2,"reverse":14}
    assert len(set(v["file"] for v in trial.NEW.values()))==11
    assert len(set(v["file"] for v in trial.REPEAT.values()))==10
    plan = get("schedule.json")
    assert len(plan) == len({r["id"] for r in plan}) == 84
    assert all(0 <= r["added_bytes"] <= 384 for r in plan)
    assert all(not r["added_bytes"] for r in plan if r["arm"]=="plain")
    assert Counter(r["block"] for r in plan)=={1:34,2:34,3:16}
    basis = get("basis.json")
    assert set(basis)==set(trial.NEW)
    changes = 0
    for key, obs in basis.items():
        a,b = obs["original"],obs["reference"]
        assert len(a)==len(b)==12
        assert a[0]!=b[0] and a[1]==b[1]
        assert trial.src(key)!=trial.src(key, True)
        changes += sum(x!=y for x,y in zip(a,b))
    assert changes==130
    assert sum(len(v) for k,v in score.reference().items() if k in trial.REPEAT)==538


def verify_coverage(retest):
    import explore
    coverage = get("coverage.json")
    assert set(coverage)==set(trial.NEW)
    for key, row in coverage.items():
        assert row["targets"] == explore.sites(key)
        if retest:
            assert explore.info(key)==row
        for arm in ("paths","names"):
            obj = row[arm]
            assert len(obj["spans"])<=8
            lines = set()
            for a,b,i in obj["spans"]:
                assert 1<=a<=i<=b<=len(trial.src(key).splitlines())
                lines.update(range(a,b+1))
            assert obj["lines"] == len(lines)
            hit = [set(group)<=lines for group in row["targets"]]
            assert any(hit)==obj["hit"] and all(hit)==obj["all"]
    for arm, numbers in (("names",[7979,12,8]), ("paths",[7788,14,11])):
        assert numbers == [sum(d[arm][k] for d in coverage.values()) for k in ("lines","hit","all")]


def verify_results(retest):
    data = score.evaluate(retest)
    assert data == get("outcomes.json")
    events = get("events.json")
    assert set(get("review.json")["rejected"]) <= set(events)
    recomputed = effect.compute(data)
    assert recomputed == get("summary.json")
    # Independent recount from event and observation records.
    reference = score.reference()
    for panel,obj in recomputed.items():
        for arm,t in obj["totals"].items():
            ids = {r["id"]:r["task"] for r in get("schedule.json") if r["arm"]==arm
                   and r["panel"]==("repeat" if panel=="eight" else panel)}
            e = [a for ident in ids for a in events[ident]]
            n = 8 if panel=="eight" else None
            wins = {i for i,task in ids.items()
                    if data["outputs"][i][:n]==reference[task][:n]}
            assert (len(wins), len(ids), len(e))==(t["solved"],t["cases"],t["ops"])
            assert sum(a["size"] for a in e)==t["bytes"]
            assert sum(a["cmd"][0]=="read" for a in e)==t["reads"]
            assert sum(len(events[i])==2 for i in wins)==t["immediate"]
            assert sum(not a["ok"] for a in e)==t["rejected"]
            print(panel,arm,t["ops"],"operations,", t["solved"],"passes")
    return recomputed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--paper",type=Path)
    cli.add_argument("--retest",action="store_true",help="execute reviewed Python fixes")
    opts = cli.parse_args()
    if not __debug__:
        cli.error("enable assertions")
    if opts.retest and sys.version_info[:3] != (3,15,3):
        cli.error("CPython 3.15.3 required for --retest")
    verify_files()
    verify_design()
    verify_coverage(opts.retest)
    import checks
    assert checks.describe()=={
        "repeat-paths":[0,9,9],"repeat-plain":[8,8,2],
        "transfer-names":[1,7,8],"transfer-paths":[0,8,8],"transfer-plain":[11,1,4]
    }
    assert checks.behavior()==get("behavior.json")
    data = verify_results(opts.retest)
    if opts.paper is not None:
        import tables
        manuscript = opts.paper.read_text()
        for table in (tables.totals,tables.contrasts):
            for row in table(data):
                assert manuscript.count(row)==1, row
    print("Verified 84 repair sessions including disjoint assignment and receipt counts.")


if __name__=="__main__":
    main()
