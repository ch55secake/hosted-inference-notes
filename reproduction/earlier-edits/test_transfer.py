"""Synthetic data to check the event grammar, source support and gates."""

import copy
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "transfer"))
from alarms import alarms, features, make, metrics, train
from evidence import best, prefix, scan, stops
from model import auc, fit, predict
from normalize import Action, groups
from patches import Target, parse_diff
from query import kind, probable

D = """diff --git a/lib/fruit.rb b/lib/fruit.rb
index 1234abc..4567abc 100644
--- a/lib/fruit.rb
+++ b/lib/fruit.rb
@@ -6,3 +6,4 @@ entry
 def measure(fruit)
-  fruit.weight
+  return 0 if fruit.nil?
+  fruit.weight.to_i
 end
@@ -20,2 +21,3 @@ other
 def tally(records)
+  return 0 if records.empty?
   records.sum
"""
A = "def measure(fruit)\n  fruit.weight\nend"
B = "def tally(records)\n  records.sum"


def read(s, cmd="cat lib/fruit.rb", full=True):
    return Action(kind(cmd), cmd, s, True, full, False, True, 100)


def test():
    p = parse_diff(D)
    assert isinstance(p, Target) and len(p.blocks) == 2 and p.strong
    assert p.blocks[0].deleted == ("  fruit.weight",)
    assert p.blocks[1].anchors == ("def tally(records)", "  records.sum")
    assert parse_diff(D.replace("20,2", "20,1")) == "counts"
    assert parse_diff(D.replace("+21,3", "+22,3")) == "order"
    assert parse_diff(D.replace("lib/", "../")) == "path"
    assert parse_diff(D + D) == "path"
    assert parse_diff(D.replace("+++ b", "+++ c")) == "file"
    assert parse_diff("new file mode 100644\n") == "structural"
    assert parse_diff("") == "empty"
    assert parse_diff(D.replace(" -6,3", " -6,0")) == "no_original"
    x = scan("", [read(A), read(B)], [p])[p]
    assert (x.file, x.site, x.literal, x.bound, x.complete) == (1, 2, 2, 2, 2)
    assert scan("", [read(A), read(B, full=False)], [p])[p].complete is None
    bad = scan("", [read(A + "\n" + B, "cat lib/fruit.rbx")], [p])[p]
    assert bad.file is bad.complete is None
    split = scan("lib/fruit.rb", [read(A + "\n" + B, "cat other.rb")], [p])[p]
    assert split.literal == 1 and split.bound is None
    numbered = "\n".join(f"{i + 1:6}\t{v}" for i, v in enumerate(A.splitlines()))
    num = scan("", [read(numbered), read(B)], [p])[p]
    assert num.complete == 2 and num.literal is None
    v = scan(
        "",
        [read(A.splitlines()[0]), read("\n".join(A.splitlines()[1:]) + "\n" + B)],
        [p],
    )[p]
    assert v.site == 2 and v.complete is None
    # No splicing a valid target from two alternatives.
    t = parse_diff(D.replace("records.sum", "records.total"))
    u = parse_diff(D.replace("-  fruit.weight", "-  fruit.mass"))
    hits = scan("", [read(A + "\n" + B)], [t, u])
    assert best(hits.values()).complete is None
    assert (
        scan("", [read("def measure(fruit)\n  fruit.weight\nx\nend\n" + B)], [p])[
            p
        ].complete
        is None
    )
    for s in (
        "git log --oneline -5",
        "git status --short",
        "cd src && cat app.txt",
        "ls -la | head -3",
        "printf x && grep -n fruit code.rb",
    ):
        assert kind(s) in ("list", "view", "search")
    for s in (
        "git log --output=log",
        "git diff --ext-diff",
        "git status && mv a b",
        "cat app.txt > result",
        "echo $(cat file)",
        "sed -i s/a/b/ data",
        "cat foo | python -",
        "cat <<END\ntext\nEND",
    ):
        assert kind(s) not in ("list", "view", "search")
    t = {
        "prompts": [],
        "usage": dict(model_calls=3, steps=3, tool_calls=2),
        "events": [
            {"type": "prompt", "messages": []},
            {"type": "assistant_message"},
            {
                "type": "tool_call",
                "tool": "bash_terminal",
                "tool_call_id": "a",
                "input": {"command": "cat lib/fruit.rb"},
            },
            {
                "type": "tool_result",
                "status": "success",
                "tool_call_id": "a",
                "content": A,
            },
            {"type": "tool_result", "status": "error", "tool_call_id": None},
            {"type": "final_message"},
            {"type": "tool_call", "tool_call_id": "b"},
        ],
    }
    g = groups(t)
    assert len(g) == 3 and g[0].lookup and not g[1].matched and g[2].kind == "last"
    for i, key, val in [
        (3, "tool_call_id", "z"),
        (4, "tool_call_id", "a"),
        (6, "tool_call_id", "a"),
    ]:
        q = copy.deepcopy(t)
        q["events"][i][key] = val
        assert groups(q) is None
    q = copy.deepcopy(t)
    q["usage"]["steps"] = 4
    assert groups(q) is None
    seq = [read(A), read("x", "git status"), read(B), read("", "mkdir receipts"), g[-1]]
    assert stops(seq)["probable"] == 3 and prefix(seq, 3) == ([1, 2, 3], [1, 2, 3])
    assert list(features("fruit.rb", seq[:2])) == list(features("fruit.rb", seq))[:2]
    assert not probable(read("a", 'python -c "print(1)"'))
    assert probable(read("a", "python -c 'p.write_text(value)'"))
    model = fit([((0,), False, 1), ((1,), True, 1)], 1)
    assert predict(model, (0,)) < 0.5 < predict(model, (1,))
    constant = fit([((0,), False, 3), ((2,), True, 1)], 0)
    assert abs(predict(constant, ()) - 0.25) < 1e-7
    assert auc([(0.5, 0, 3), (0.5, 1, 2)]) == 0.5
    assert auc([(0.25, 1, 1), (0.75, 0, 1)]) == 0
    assert auc([(0.25, 0, 1), (0.75, 1, 1)]) == 1
    assert auc([(0.5, 0, 1)]) is None
    rng = random.Random(19)
    for i in range(50):
        values = [(rng.randrange(6), rng.randrange(2), rng.random()) for j in range(24)]
        ref = sum(
            a[2] * b[2] * ((a[0] > b[0]) + 0.5 * (a[0] == b[0]))
            for a in values
            for b in values
            if a[1] and not b[1]
        )
        total = sum(a[2] * b[2] for a in values for b in values if a[1] and not b[1])
        assert abs(auc(values) - ref / total) < 1e-12
    d = [
        make(("opus", 0), "fruit", seq, 3, x, True, True, "x", "a"),
        make(("sol", 0), "name", seq, 3, bad, True, False, "y", "b"),
        make(("sol", 1), "name", seq, 3, bad, False, False, "y", "b"),
    ]
    models = train(d)
    g = alarms(d, models)
    assert (
        g["oracle"]["gain"] == 1 and g["at2"]["hit"] == 1 and g["at2"]["promote"] == -1
    )
    assert metrics(d, "matching", models)["attempts"] == 2
    assert metrics(d, "next", models)["attempts"] == 3
    return 50


if __name__ == "__main__":
    print("Transfer checks passed, including", test(), "concordance comparisons")
