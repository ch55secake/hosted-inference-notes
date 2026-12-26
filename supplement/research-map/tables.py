"""Generate the two numeric table bodies printed by paper 41."""
from shared import get

LABEL = {"plain":"Ordinary","paths":"Paths","names":"Names"}


def totals(summary):
    for panel, token in (("transfer","New"),("repeat","Repeat"),("eight","Initial")):
        obj = summary[panel]
        for arm in ("plain","names","paths"):
            if arm not in obj["totals"]:
                continue
            r = obj["totals"][arm]
            yield (f"{token} & {LABEL[arm]} & {r['solved']}/{r['cases']} & "
                   f"{r['reads']} & {r['ops']} & {r['bytes']:,} & "
                   f"{r['per_solve']:.2f}"+r" \\")


def interval(bounds):
    return "[" + ", ".join(f"{v*100:.1f}" for v in bounds) + "]"


def contrasts(summary):
    for panel, token in (("transfer","New"),("repeat","Repeat"),("eight","Initial")):
        d = summary[panel]["contrasts"]
        for left, right in (("paths","plain"),("names","plain"),("paths","names")):
            key = left+"-"+right
            if key not in d:
                continue
            pair = d[key]
            t, g = pair["tasks"]["relative"],pair["modules"]["relative"]
            name = LABEL[left][0] + "/" + LABEL[right][0]
            yield (f"{token} & {name} & {t['value']*100:.1f} & {interval(t['interval'])} & "
                   f"{interval(g['interval'])} & {interval(g['leave_one'])}" + r" \\")


if __name__=="__main__":
    summary = get("summary.json")
    for table in (totals, contrasts):
        print(*table(summary), sep="\n")
