"""Select outcome-free Claude Code comparison blocks. Standard library only."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
HF = "bb24d8824d322d53b4e2de9e6297bc777a02b251"
PROJECT = "9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e"
DIGESTS = {
    "runs.jsonl":"ac62544f27b6654be47d014b1c2b6de036ae0aad349391ac2160b3f37ec1508c",
    "arms.mjs":"e7d426cd6da78c3866b72f171d5851e301e4f5b9194b9e98c367371e9502f34b",
    "swe-skills.ndjson":"4d6d2a9d5a94a0c35f969d5bcf62753e611d439a40216560002a577dfb2204df",
    "swe-concise.ndjson":"e79191a0849b2a0c462ecd55b18ac4e6afba29f8d4ae9932361cdb90b452b8d7",
    "screen-tools.ndjson":"b1cbae690494cd9d0b1be4648cbe0c041e3df606a087c98530dce043f4bccf28",
    "swe-streams.ndjson":"d8be4a9c9a9c9b89e92cbc9e500ed0107ced779a7c38fc52f6baa585746b4fd9",
}
DJANGO = "accept-header admin-deferred-fk cloned-union date-overflow jsonl-separators negated-null sliced-formset xor-joins".split()
# Each row is (issues, rounds, configurations).
PANELS = {
    "swe-skills.ndjson":(26,2,("slimconcise","slimskills")),
    "swe-concise.ndjson":(8,10,("stock","noconcise","slimskills")),
    "screen-tools.ndjson":(8,2,("stock","slim","slimconcise","slimskills","max")),
    "swe-streams.ndjson":(75,1,("stock","slimskills","max")),
}
MODEL = "claude-sonnet-5-6"
CLI = "2.1.358"
SELECT = re.compile(rb'"(task|arm|source)"\s*:\s*"([A-Za-z0-9_.-]+)"')


def ids():
    blob = (ROOT.parent/"research-expansion"/"eligible.txt").read_bytes()
    assert sha256(blob).hexdigest()=="7c5320cee95247416eb30ba3d4d484ba658f468384a130dfcd94325c9aeec3bf"
    return blob.decode("ascii").splitlines()


def fetch(name):
    expected = DIGESTS[name]
    if name=="runs.jsonl":
        url = f"https://huggingface.co/datasets/mertdurukan/halftoken-runs/resolve/{HF}/{name}"
    else:
        url = f"https://raw.githubusercontent.com/mertdurukan/halftoken/{PROJECT}/bench/{name}"
    with urlopen(Request(url, headers={"User-Agent":"Claude-settings-research/1.0"}),timeout=45) as f:
        blob = f.read(2_000_000)
    if sha256(blob).hexdigest()!=expected:
        raise ValueError(f"source hash mismatch for {name}")
    return blob


def selected(data, source=None):
    allowed = set(ids())
    seen = set()
    for line in data.splitlines():
        tags = {k.decode():v.decode() for k,v in SELECT.findall(line)}
        file = source or tags.get("source")
        if file not in PANELS:
            continue
        _, rounds, arms = PANELS[file]
        django = file.startswith("screen")
        if tags.get("arm") not in arms or tags.get("task") not in (DJANGO if django else allowed):
            continue
        row = json.loads(line)
        if file=="swe-streams.ndjson" and row["pair"]==2:
            continue
        assert row["claude"]==CLI and row["suite"]==("django" if django else "swe")
        if source is None:
            assert row["model"]==MODEL and row["source"]==file
        else:
            assert row["models"]==[MODEL]
        assert row["task"]==tags["task"] and row["arm"]==tags["arm"]
        assert type(row["pair"]) is int and 1<=row["pair"]<=rounds
        key=(file,row["task"],row["pair"],row["arm"])
        assert key not in seen
        seen.add(key)
        yield key,row


def block(key,row):
    f,task,pair,arm=key
    if f.startswith("screen"):
        return (None,None,None)
    assert row["repo"] in ("django","sympy") and task.startswith(row["repo"]+"__")
    assert type(row["order"]) is int
    assert row.get("shard") is None or type(row["shard"]) is int
    return (row["repo"],row["order"],row.get("shard"))


def validate(index):
    assert len(index)==649
    for f,(tasks,n,arms) in PANELS.items():
        ix = {k:v for k,v in index.items() if k[0]==f}
        keys = {k[1] for k in ix}
        assert len(keys)==tasks
        assert set(ix)=={(f,k,p,a) for k in keys for p in range(1,n+1) for a in arms}
        count = sum(len({ix[f,k,p,a] for a in arms})==1 for k in keys for p in range(1,n+1))
        print(f,tasks,n,arms,count,"fully aligned slots")
    blob = json.dumps([(*k,*index[k]) for k in sorted(index)],separators=(",",":")).encode()
    return sha256(blob).hexdigest()


def design():
    fetch("arms.mjs")
    index = {k:block(k,r) for k,r in selected(fetch("runs.jsonl"))}
    for f in PANELS:
        match = {k:block(k,r) for k,r in selected(fetch(f),f)}
        assert match == {k:v for k,v in index.items() if k[0]==f}
    return validate(index)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    print("Design digest",design())
