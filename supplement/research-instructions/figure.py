"""Draw the paired means from whole-task totals with standard LaTeX."""
import json

from design import HERE, DJANGO
from study import CONTRASTS

NAMES = ["Header","Admin key","Union","Date","JSON Lines","Null","Formset","Joins"]


def picture(data):
    labels=["Custom vs. Concise","Concise vs. stock"]
    plots=[data[":".join(CONTRASTS[j])] for j in (0,3)]
    starts=[68,252]
    assert len(NAMES)==len(DJANGO)
    out=[r"\setlength{\unitlength}{1pt}",r"\begin{picture}(405,157)"]

    def put(x,y,body):
        out.append(r"\put("+f"{x:.2f},{y:.2f}"+"){"+body+"}")

    def centered(x,y,body):
        put(x,y,r"\makebox(0,0){"+body+"}")

    for j,name in enumerate(NAMES):
        put(58,125-14*j,r"\makebox(0,0)[r]{"+name+"}")
    for left,title,chart in zip(starts,labels,plots,strict=True):
        centered(left+72,145,r"\textbf{"+title+"}")
        put(left,16,r"\line(1,0){144}")
        for tick in range(0,13,2):
            x=left+12*tick
            put(x,13,r"\line(0,1){3}")
            centered(x,5,str(tick))
        for j,pair in enumerate(chart["tasks"]):
            y=125-14*j
            a,b=[left+12*r["requests"]/r["n"] for r in pair]
            assert left<=min(a,b)<=max(a,b)<=left+144
            if a==b:
                centered(a,y,r"$\times$")
                continue
            assert abs(a-b)>4
            put(min(a,b)+2,y,r"\line(1,0){"+f"{abs(a-b)-4:.2f}"+"}")
            put(a,y,r"\circle{4}")
            put(b,y,r"\circle*{4}")
    out.append(r"\end{picture}")
    return "\n".join(out)


if __name__=="__main__":
    print(picture(json.loads((HERE/"results.json").read_text())["contrasts"]))
