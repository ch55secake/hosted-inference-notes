"""Recount the paired outcomes offline. No agent submissions are executed by default."""
import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
from zipfile import ZipFile

import additional
import analyze
import rounding
import bench
import cases
import grade
import localize
import prepare

ROOT = Path(__file__).resolve().parent


def get(name):
    return json.loads((ROOT / (name + ".json")).read_bytes())


def check_sources():
    with ZipFile(ROOT / "cpython-source.zip") as z:
        manifest = get("upstream")["files"]
        assert set(z.namelist()) == set(manifest)
        for name, record in manifest.items():
            source = z.read(name)
            tag = f"blob {len(source)}\0".encode()
            assert sha1(tag + source).hexdigest() == record["installed"] == record["blob"]
            if name == "LICENSE.txt":
                assert source == (ROOT / "PSF-LICENSE.txt").read_bytes()
            else:
                assert sha256(source).hexdigest() == cases.DATA["files"][name]


def recount():
    """Derive primary totals from case-level answers without the scoring code."""
    rows = get("schedule")
    outputs = get("outcomes")
    events = get("events")
    report = get("summary")
    found = {}
    for arm in prepare.ARMS:
        chosen = [r for r in rows if r["arm"] == arm]
        assert len(chosen) == 18
        immediate = set()
        passed = set()
        n = size = reads = 0
        for row in chosen:
            ident, case = row["id"], row["task"]
            log = events[ident]
            assert outputs["basis"][case]["original"][0] != outputs["basis"][case]["reference"][0]
            if outputs["outputs"][ident] == outputs["basis"][case]["reference"]:
                assert log[-1]["ok"] and log[-1]["cmd"] == ["submit"]
                passed.add(case)
                if [e["cmd"] for e in log] == [["issue"], ["submit"]]:
                    immediate.add(case)
            n += len(log)
            size += sum(e["size"] for e in log)
            reads += sum(e["cmd"][:1] == ["read"] for e in log)
        stored = report["totals"][arm]
        assert (n, reads, size, len(passed), len(immediate)) == (
            stored["interactions"], stored["reads"], stored["response_bytes"],
            stored["solved"], stored["first"])
        found[arm] = immediate
    for a, b in analyze.PAIRS:
        pair = report["pairs"][a + "-" + b]
        assert pair["first"]["plus"] == len(found[a]-found[b])
        assert pair["first"]["minus"] == len(found[b]-found[a])
        # Count signs by successive integer convolution rather than binomial coefficients.
        discordant = len(found[a] ^ found[b])
        null = [1]
        for _ in range(discordant):
            null = [x+y for x,y in zip(null+[0], [0]+null)]
        threshold = abs(len(found[a])-len(found[b]))
        p = sum(x for j,x in enumerate(null) if abs(2*j-discordant) >= threshold)/sum(null)
        assert p == pair["first"]["p"]


def verify(retest=False, paper=None):
    for name in ("frozen.sha256", "SHA256SUMS"):
        for row in (ROOT / name).read_text().splitlines():
            digest, file = row.split("  ", 1)
            assert Path(file).name == file and sha256((ROOT / file).read_bytes()).hexdigest() == digest
    check_sources()
    events = get("events")
    review = get("review")
    assert sha256((ROOT / "events.json").read_bytes()).hexdigest() == review["events_sha256"]
    data = get("outcomes")
    assert grade.grade(events, review["rejected"], retest, None if retest else data) == data
    assert analyze.summarize(data) == get("summary")
    assert bench.describe(get("timing")) == get("overhead")
    if retest:
        assert localize.annotated() == get("locations")
    recount()
    additional.verify(retest)
    rounding.verify()
    if paper:
        import tables
        tex = paper.read_text()
        for name, block in tables.blocks():
            assert tex.count(block) == 1, name
    print("Source hashes, receipts, checks, paired totals and uncertainty verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retest", action="store_true",
                        help="Execute reviewed repairs in CPython 3.15.3")
    parser.add_argument("--paper", type=Path)
    if not __debug__:
        parser.error("Use assertions")
    args = parser.parse_args()
    verify(args.retest, args.paper)
