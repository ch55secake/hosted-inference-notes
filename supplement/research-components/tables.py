"""Recreate all table body rows of paper 42 from numeric results."""
import json
from report import ROOT, SKILLS, STYLE, STREAM, SCREEN, LABELS, PANELS, SCALE

TITLES = {SKILLS:"Skills", STYLE:"Style", SCREEN:"Tools", STREAM:"Streams"}
KEYS = {
    SKILLS:("slimconcise->slimskills",),
    STYLE:("stock->noconcise","noconcise->slimskills","stock->slimskills"),
    SCREEN:("stock->slim","slim->slimconcise","slimconcise->slimskills",
            "stock->slimskills","slimskills->max","stock->max"),
    STREAM:("stock->slimskills","slimskills->max","stock->max")
}


def cells(*args):
    return " & ".join(str(x) for x in args)+r" \\"


def totals(d):
    for name,label in TITLES.items():
        panel=d["panels"][name]
        for arm in PANELS[name+".ndjson"][2]:
            a=panel["arms"][arm]
            yield cells(label, LABELS[arm],f"{a['pass']}/{a['runs']}",a['calls'],a['turns'],
                        f"{a['calls']/a['pass']:.2f}",f"{a['output']:,}",f"{a['price']/SCALE:.2f}")


def comparisons(d):
    for name,label in TITLES.items():
        panel=d["panels"][name]
        for key in KEYS[name]:
            c=panel["comparisons"][key]
            joint=c["by_pass"]["11"]
            metric="relative_calls_per_pass"
            lo,hi=c["bootstrap"][metric]["interval"]
            title=r" $\to$ ".join(LABELS[k] for k in key.split("->"))
            yield cells(label,title,f"{c['delta'][metric]*100:.1f}",
                        f"[{lo*100:.1f}, {hi*100:.1f}]",
                        joint["blocks"],joint["alternative_calls"]-joint["reference_calls"])


def changes(d):
    p=d["panels"][STYLE]["comparisons"]["noconcise->slimskills"]["by_pass"]
    for k,label in (("00","Neither"),("01","Concise only"),("10","Default style only"),("11","Both")):
        g=p[k]
        yield cells(label,g["blocks"],g["reference_calls"],g["alternative_calls"],
                    g["alternative_calls"]-g["reference_calls"])


def repos(d):
    for project,name in (("django","Django"),("sympy","SymPy")):
        a=d["stream_repositories"][project]
        for arm in ("stock","slimskills","max"):
            obj=a["arms"][arm]
            yield cells(name, LABELS[arm],f"{obj['pass']}/{obj['runs']}",obj["calls"],obj["turns"],
                        obj["Bash"],obj["calls"]-obj["Bash"])


if __name__=="__main__":
    data=json.loads((ROOT/"results.json").read_text())
    for fn in (totals,comparisons,changes,repos):
        print(*fn(data),sep="\n",end="\n\n")
