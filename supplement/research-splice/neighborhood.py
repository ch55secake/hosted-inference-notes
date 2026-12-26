"""Fixed local search on the source or a rejected full rewrite. Run only on the study's tasks."""
import ast
from collections import Counter
import json
import sys
import itertools
from time import perf_counter_ns

from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from judge import lab, code_hash, visible, elapsed
from decoder import edits

LIMIT = 192


def mutate(task, root, is_source):
    initial = perf_counter_ns()
    check = visible(task)
    calls = Counter()
    def test(p):
        if p:
            calls['runs'] += 1
            return lab.timed(.025, check, p, default=False, phase='local')
        return False
    trials = []
    labels = []
    first = None
    valid = lab.build(root) if root else None
    if task['examples'] and valid and not (is_source and lab.timed(.25,check,valid,default=False,phase='source')):
        tree = ast.parse(root)
        if len(list(ast.walk(tree))) <= 600:
            for i, (priority, kind, candidate) in enumerate(itertools.islice(edits(tree), LIMIT),1):
                if lab.COUNTS['local_timeout']>=3:
                    break
                calls['examined'] = i
                if not test(lab.build(candidate)):
                    continue
                portable = ast.unparse(candidate)
                if not test(lab.build(portable)):
                    continue
                if first is None:
                    first = portable
                if code_hash(portable) not in trials:
                    labels.append(dict(trial=i,group=priority,edit=kind,ms=elapsed(initial)))
                    trials.append(code_hash(portable))
    return first, dict(labels=labels,**calls,n=len(trials),sha=code_hash(first),ms=elapsed(initial),timeouts=lab.COUNTS['local_timeout'])


if __name__ == '__main__':
    lab.seal()
    task,original,is_source = json.load(sys.stdin)
    start=perf_counter_ns()
    try:
        record=mutate(task,original,is_source)
    except lab.Expired:
        # A signal pending when the timer was cancelled can arrive late.
        record=None,dict(n=0,sha=None,ms=elapsed(start),labels=[],aborted=True,
                         timeouts=1+lab.COUNTS['local_timeout'])
    print(json.dumps(record))
