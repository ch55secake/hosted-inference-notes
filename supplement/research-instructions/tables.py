"""Create the manuscript table bodies from the saved comparisons."""
import json

import collect
from design import HERE
from study import CONTRASTS


def row(*items):
    return " & ".join(map(str,items))+r" \\"


def change(z,places=1):
    return "$"+format(z*100,f".{places}f")+"$"


def price(total):
    return f"{total['price']/collect.SCALE:.2f}"


def blocks(comparisons):
    c=[comparisons[":".join(code)] for code in CONTRASTS]
    x,y=c[0]["totals"]
    z=c[2]["totals"][1]
    names=["Concise","Custom","Flag off"]
    yield [row(name,f"{t['solved']}/{t['n']}",t["requests"],t["turns"],
               f"{t['rate']:.2f}",f"{t['output']:,}",price(t))
           for name,t in zip(names,(x,y,z),strict=True)]
    delta=c[0]["changes"]
    stats=c[0]["intervals"]
    yield [row(title,*(change(value,2) for value in (delta[k],*stats[k]["limits"])))
           for title,k in (("Requests per pass","rate"),("All requests","requests"),
                           ("Turns","turns"),("Client estimate","price"),
                           ("Output tokens","output"),("Pass fraction (points)","pass_fraction"))]
    yield [row(name,t["tools"]["Bash"],t["tools"]["Read"],t["tools"]["Grep"],
               t["tools"]["Edit"],f"{t['finalChars']:,}",f"{t['interimChars']:,}")
           for name,t in zip(names,(x,y,z),strict=True)]
    rows=[]
    for i,tag in [(3,"Django"),(4,"Screen"),(5,"Repeat"),(6,"Screen 2"),
                  (7,"Menu"),(8,"Small"),(9,"Small bundle")]:
        d=c[i]
        a,b=d["totals"]
        l,r=d["cells"]["11"]
        lower,upper=d["intervals"]["rate"]["limits"]
        assert a["solved"]==b["solved"]==l["n"]
        rows.append(row(tag,f"{a['solved']}/{a['n']}",a["requests"],b["requests"],
                        change(d["changes"]["rate"]),
                        f"$[{lower*100:.1f}, {upper*100:.1f}]$",
                        r["requests"]-l["requests"],change(d["changes"]["price"])))
    yield rows
    yield [row(label,a["requests"],a["turns"],a["tools"]["Bash"],
               f"{a['finalChars']:,}",f"{a['output']:,}",price(a))
           for label,a in zip(("English","Chinese","Turkish","Turkish + suffix"),
               (c[11]["totals"][0],c[13]["totals"][1],c[10]["totals"][0],c[10]["totals"][1]),strict=True)]


if __name__=="__main__":
    result=json.loads((HERE/"results.json").read_text())
    for block in blocks(result["contrasts"]):
        print("\n".join(block)+"\n")
