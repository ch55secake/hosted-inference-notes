"""One sealed process per selection or audit, reusing paper 11's restricted runtime."""
from collections import Counter
from hashlib import sha256
import ast
import itertools
import json
from pathlib import Path
import sys
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'research-mechanisms')]
from edits import unfence, parse, direct, choices, pair
import worker as lab

CAP = 32


def elapsed(t):
    return round((perf_counter_ns()-t)*1e-6,4)


def code_hash(text):
    if text is None:
        return None
    return sha256(text.encode()).hexdigest()


def seeds(row):
    if not row.get('entry'):
        return []
    return [tuple(ast.literal_eval(a) for a in n.args) for n in ast.walk(ast.parse(row['examples']))
            if isinstance(n,ast.Call) and getattr(n.func,'id',None)==row['entry']]


def visible(row):
    if row.get('entry'):
        tests = lab.build(row['examples'])
        assert tests is not None
        return lambda p: lab.check_he(p,row['entry'],tests)
    return lambda p: lab.check_stdio(p,row['examples'])


def eligible(task):
    # Filter only on visible inputs and execution of the original Python.
    code = lab.build(task['source'])
    if not code:
        return {'eligible':False, 'reason':'invalid'}
    outcomes = []
    for x,y in task['examples']:
        value = lab.timed(.15,lab.output,code,x,phase='pre')
        outcomes.append('error' if value is None else ('ok' if value==tuple(y.split()) else 'wrong'))
    if 'wrong' in outcomes and 'error' not in outcomes:
        return {'eligible':True,'visible':outcomes}
    return {'eligible':False,'reason':'error' if 'error' in outcomes else 'green'}


def select(task, answers):
    start = perf_counter_ns()
    check = visible(task)
    src = task['source'].splitlines()
    picks, log, counts = {}, {}, Counter()
    def assess(text, seconds=.25):
        t = perf_counter_ns()
        program = lab.build(text) if text is not None else None
        success = program is not None and lab.timed(seconds, check, program, default=False, phase='selection')
        return dict(valid=bool(program), green=success, check_ms=elapsed(t))
    def save(k, text, meta):
        picks[k] = text
        log[k] = dict(meta,sha=code_hash(text))

    for method in ('rewrite','search','range'):
        if method not in answers:
            continue
        t = perf_counter_ns()
        answer = answers[method]
        if method == 'rewrite':
            code = unfence(answer)
        elif method == 'search':
            code = pair(answer,src)
        else:
            hint = parse(answer)
            code = direct(src,hint)
        info = assess(code)
        save(method,code,dict(info,ms=elapsed(t)))
    if 'range' in answers:
        raw = picks['range']
        base = log['range']
        captures = {}
        steps = []
        if not base['green'] and task['examples'] and hint and hint.lines:
            t = perf_counter_ns()
            # Test only the grammar defined in edits.py. Stop after first success.
            for ix,(code,edit) in enumerate(itertools.islice(choices(src,hint),CAP),1):
                info = assess(code,.025)
                trial = dict(**info,**edit,trial=ix,ms=elapsed(t))
                steps.append(trial)
                if not info['valid']:
                    continue
                if ix == 1 and not base['valid']:
                    captures['syntax'] = (code,trial)
                if info['green']:
                    captures['placed'] = (code,trial)
                    if edit['shift']<=1:
                        captures['one'] = (code,trial)
                    if edit['shift']<=2:
                        captures['two'] = (code,trial)
                    if ix<=4:
                        captures['four'] = (code,trial)
                    if not edit['shift']:
                        captures['indent'] = (code,trial)
                    break
            total = elapsed(t)
        else:
            total = 0.0
        for k in ['syntax','indent','one','two','four','placed']:
            code,meta = captures.get(k,(raw,base))
            save(k,code,meta)
        counts = dict(parse_ok=bool(hint), n=len(steps), runs=sum(z['valid'] for z in steps),
                      extra_ms=total,
                      near1=sum(z['shift']<=1 for z in steps),
                      near2=sum(z['shift']<=2 for z in steps),
                      first4_ms=steps[3]['ms'] if len(steps)>4 else total,
                      selection_timeouts=lab.COUNTS['selection_timeout'])
    return dict(id=task['id'],meta=log,search=counts,picks=picks,total_ms=elapsed(start))


def audit(label,picks):
    if label.get('entry'):
        grade, info = lab.grade_he(label,seeds(label))
    else:
        grade, info = lab.grade_apps(label['tests'])
    outcomes = {}
    for k,text in picks.items():
        p = lab.build(text) if text is not None else None
        outcomes[k] = grade(p) if p else dict(blind=False,pack=False,timed_out=False)
    return dict(id=label['id'],outcomes=outcomes,**info)


def feedback(task, text):
    """The next call may see only examples from the original request."""
    code = lab.build(text) if text else None
    if not code:
        return dict(note="The last program could not be compiled in the restricted Python environment.")
    if task.get("entry"):
        return dict(note="The last program failed at least one displayed example or could not be called.")
    for ix,(x,y) in enumerate(task["examples"],1):
        ans=lab.timed(.25,lab.output,code,x,phase="feedback")
        if ans is None:
            return dict(note=f"The last program timed out or raised an error on example {ix}.")
        if ans!=tuple(y.split()):
            obs=" ".join(ans)[:256]
            return dict(note=f"The last program failed example {ix}. Its output starts with {obs!r}.")
    return dict(note="The last program failed the combined check of the displayed examples.")


if __name__ == '__main__':
    lab.seal()
    args = json.load(sys.stdin)
    op = sys.argv[1]
    result = {'eligible':eligible,'select':select,'audit':audit,'feedback':feedback}[op](*args)
    print(json.dumps(result,allow_nan=False))
