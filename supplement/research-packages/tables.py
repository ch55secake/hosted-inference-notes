"""Reproduce the numerical table rows in the manuscript."""
from common import REPORTS, read

ARMS=("Ordinary","Locations")


def row(*cells):
    return " & ".join(map(str,cells))+r" \\"


def num(x):
    return f"{x:,}"


def blocks(summary,extended=None):
    total=summary["splits"]["total"]
    first=[]
    for tag,arm in zip(ARMS,REPORTS,strict=True):
        v=total[arm]
        first.append(row(tag,f"{v['solved']}/{v['sessions']}",v["reads"],v["rejected"],
                         v["ops"],f"{v['rate']:.3f}",num(v["bytes"])))
    second=[]
    for k,t,scale in (("rate","Operations per pass",1),("relative_rate",r"Relative rate (\%)",100),
                      ("ops_per_case","Operations per assignment",1),
                      ("pass","Pass fraction (points)",100),
                      ("relative_bytes",r"Relative reply bytes (\%)",100)):
        v=summary["bootstrap"][k]
        places=3 if scale==1 else 2
        second.append(row(t,*(f"${z*scale:.{places}f}$" for z in (v["value"],*v["limits"]))))
    third=[]
    for field,label in (("commands","Click"),("iterables","more-itertools"),("versions","packaging"),
                        ("round_1","Blocks 1 and 2"),("round_2","Blocks 3 and 4"),
                        ("without_commands","Omit Click"),("without_iterables","Omit more-itertools"),
                        ("without_versions","Omit packaging")):
        d=summary["splits"][field]
        a,b=d["plain"],d["names"]
        third.append(row(label,a["sessions"],a["ops"],b["ops"],a["solved"],b["solved"],
                         f"${100*(b['rate']/a['rate']-1):.2f}$",
                         f"${100*(b['bytes']/a['bytes']-1):.2f}$"))
    fourth=[]
    for tag,arm in zip(ARMS,REPORTS,strict=True):
        a=total[arm]
        j=summary["recorded_pairing"]["on_joint"][arm]
        fourth.append(row(tag,a["initial_search"],a["any_search"],num(a["first"]),num(a["later"]),
                          j["ops"],num(j["bytes"])))
    yield from (first,second,third,fourth)
    if extended is not None:
        fifth=[]
        for tag,arm in zip(ARMS,REPORTS,strict=True):
            a=extended["totals"][arm]
            passes=[extended["projects"][p][arm]["solved"] for p in ("commands","iterables","versions")]
            fifth.append(row(tag,*passes,f"{a['solved']}/{a['sessions']}",len(extended["mismatch"][arm]),
                            f"{a['rate']:.3f}"))
        yield fifth


def lines(summary,extended=None):
    for block in blocks(summary,extended):
        yield from block


if __name__=="__main__":
    import sys
    value=read("extended_summary.json") if "--extended" in sys.argv else None
    for block in blocks(read("summary.json"),value):
        print("\n".join(block)+"\n")
