"""Exploratory checks on grade variation and unobserved work inside Bash calls."""
from collections import Counter
from fractions import Fraction
import json
from design import PANELS,HERE
import study
import collect


def threshold(n0,b0,n1,b1,reference=1):
    """Equal total at (n1 - b1) + b1 * alternative.

    Every non-Bash request has unit weight. Bash weights are mean work
    under each arm in the same units. A zero Bash count is insensitive
    to that weight. Neither weight is available in these records.
    """
    if not all(type(n) is int for n in (n0,n1,b0,b1)) or not (0<=b0<=n0 and 0<=b1<=n1):
        raise ValueError("invalid totals")
    if type(reference) is not int or reference<1:
        raise ValueError("use a positive integer reference weight")
    return Fraction(n0-b0+b0*reference-n1+b1,b1) if b1 else None


def sensitivity(result):
    left,right=result["totals"]
    a,b=left["requests"],right["requests"]
    s,t=left["tools"]["Bash"],right["tools"]["Bash"]
    values=[threshold(a,s,b,t,j) for j in (1,2)]
    # A ratio with different grade denominators equalizes at a different weight.
    same_rate=None
    if left["solved"] and right["solved"] and t:
        same_rate=str(Fraction(a*right["solved"]-(b-t)*left["solved"],t*left["solved"]))
    return dict(bash_change=t-s,other_change=b-t-a+s,
                cost_per_pass_tie_at_unit_reference=same_rate,
                bash_break_even=[str(x) if x is not None else None for x in values])


def grade_check(rows):
    grades={}
    for r in rows:
        name=PANELS[r["panel"]][0][r["task"]]
        counts=grades.setdefault(name,[0,0])
        counts[int(r["passed"]==r["of"])]+=1
    return {"grades":grades,"constant":sum(0 in v for v in grades.values()),
            "histogram":dict(Counter("always pass" if a==0 else "always fail" if b==0 else "variable"
                                     for a,b in grades.values()))}


def calculate(rows,result):
    return {**grade_check(rows),
            "work":{k:sensitivity(v) for k,v in result["contrasts"].items()}}


if __name__=="__main__":
    data=calculate(collect.load(),json.loads((HERE/"results.json").read_text()))
    study.save(HERE/"additional.json",data)
    print(data["histogram"])
