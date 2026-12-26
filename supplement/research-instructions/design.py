"""Lock the data sources, eligibility, and the complete matched layout.

Read only public tags and design metadata for the selected records.
No measurement or participant content is printed, stored or executed.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
HF = "bb24d8824d322d53b4e2de9e6297bc777a02b251"
COMMIT = "9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e"
CLI = "2.1.358"
MODEL = "claude-sonnet-5-6"
HASHES = {
    "runs.jsonl": "ac62544f27b6654be47d014b1c2b6de036ae0aad349391ac2160b3f37ec1508c",
    "arms.mjs": "e7d426cd6da78c3866b72f171d5851e301e4f5b9194b9e98c367371e9502f34b",
    "run.mjs": "c51c7a164bce76cb35c50ccead06692247d89090dee8599bdabaca883d8a54fa",
    "styles/halftoken.md": "bfb68ffe2ac6b02c283e0301aadf8017d46eb36bc745d8b9577b13b00563f3b8",
    "screen-style.ndjson": "4f5701774248e3694946619a315372e691533f5df3ee95c673f71339301c71e2",
    "screen-django.ndjson": "68d6465efe3158650c3ea847d6cee6f83ef1a9797c514bc3fce5d855b7742ea0",
    "screen-tools.ndjson": "b1cbae690494cd9d0b1be4648cbe0c041e3df606a087c98530dce043f4bccf28",
    "final-django.ndjson": "5001ba45601437f82f3ad455a56760f41c998f06e1e802cf627e70fcb574b32a",
    "final-small.ndjson": "e0cbe7891758cf5cb5a56997e5c50cb192e27c94e3b0bc0642f192a6d241ae95",
    "default-small.ndjson": "d92f7c9070000cea5f4a8ec4b04a528183c47f5a0d0ce615d3b8351ae252799a",
    "language.ndjson": "ddf573c43d1bff7de8d38673cddee65326db50dfd20a576ae072f739521490f2",
}
DJANGO = "accept-header admin-deferred-fk cloned-union date-overflow jsonl-separators negated-null sliced-formset xor-joins".split()
SMALL = "billing-bug config-spec ledger-feature".split()
PANELS = {
    "screen-style": (DJANGO,3,("slimskills","style","stylebare")),
    "final-django": (DJANGO,5,("stock","concise")),
    "screen-django": (DJANGO,2,("stock","stock2","concise")),
    "screen-tools": (DJANGO,2,("slim","slimconcise")),
    "language": (DJANGO,3,("stock","chinese","turkish","turkishIn")),
    "final-small": (SMALL,10,("stock","concise")),
    "default-small": (SMALL,10,("stock","slimskills")),
}
TAG = re.compile(rb'"(source|arm|task)"\s*:\s*"([A-Za-z0-9_.-]+)"')


def keys():
    return {(p,t,n,a) for p,(tasks,rounds,arms) in PANELS.items()
            for t in tasks for n in range(1,rounds+1) for a in arms}


def digest(blob):
    return sha256(blob).hexdigest()


def fetch(name):
    expected = HASHES[name]
    if name=="runs.jsonl":
        url=f"https://huggingface.co/datasets/mertdurukan/halftoken-runs/resolve/{HF}/runs.jsonl"
    else:
        url=f"https://raw.githubusercontent.com/mertdurukan/halftoken/{COMMIT}/bench/{name}"
    request=Request(url,headers={"User-Agent":"coding-interactions-data-audit/1.0"})
    with urlopen(request,timeout=40) as response:
        body=response.read(2_000_001)
    if digest(body)!=expected:
        raise ValueError("unexpected digest for "+name)
    return body


def project(raw,panel=None):
    result={}
    for line in raw.splitlines():
        tags={k.decode():v.decode() for k,v in TAG.findall(line)}
        f=panel or tags.get("source","").removesuffix(".ndjson")
        if f not in PANELS:
            continue
        tasks,rounds,arms=PANELS[f]
        task,arm=tags.get("task"),tags.get("arm")
        if arm not in arms or task not in tasks:
            continue
        r=json.loads(line)
        assert r["task"]==task and r["arm"]==arm and r["claude"]==CLI
        assert r["suite"]==("small" if tasks==SMALL else "django")
        if panel is None:
            assert r["source"]==f+".ndjson" and r["model"]==MODEL
        else:
            assert r["models"]==[MODEL]
        n=r["pair"]
        assert type(n) is int and 1<=n<=rounds
        k=f,task,n,arm
        assert k not in result
        result[k]=r
    assert result.keys()=={k for k in keys() if not panel or k[0]==panel}
    return result


def sources():
    for name in ("arms.mjs","run.mjs","styles/halftoken.md"):
        fetch(name)
    combined=project(fetch("runs.jsonl"))
    local={}
    for p in PANELS:
        group=project(fetch(p+".ndjson"),p)
        local.update(group)
    assert combined.keys()==local.keys()==keys()
    assert len(combined)==448
    return combined,local


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    hub,original=sources()
    print(len(hub),"complete records",digest(json.dumps(sorted(hub)).encode()))
