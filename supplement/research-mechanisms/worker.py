"""One problem per sealed macOS subprocess. Only for the pinned benchmark."""
import ast
import bisect
import builtins
import collections
import copy
import ctypes
import fractions
import functools
import hashlib
import heapq
import io
import itertools
import json
import math
import operator
import os
from pathlib import Path
import queue
import random
import re
import resource
import signal
import socket
import string
import sys
from time import perf_counter
import types
import typing
import warnings

sys.path.insert(0, str(Path(__file__).parent))
from decoder import search, project, best_pivot, LIMIT

MODULES = {m.__name__: m for m in (bisect, collections, copy, fractions, functools, hashlib,
                                   heapq, itertools, math, operator, queue, random, re, string, typing)}
SAFE = {n: getattr(builtins, n) for n in (
    "abs all any bin bool chr dict divmod enumerate filter float format frozenset int isinstance "
    "len list map max min next ord pow range reversed round set sorted str sum tuple type zip "
    "Exception ValueError IndexError KeyError ZeroDivisionError StopIteration EOFError"
).split()}
COUNTS = collections.Counter()
MAX_BITS = 5_000_000  # #83 includes 10**1,000,000 even in the NoExtreme suite
WIDE = "--wide" in sys.argv


class Expired(BaseException):
    pass


def expire(*_):
    raise Expired


def seal():
    if sys.platform != "darwin" or not sys.flags.isolated or sys.flags.optimize:
        raise RuntimeError("requires macOS, -I, and enabled assertions")
    warnings.simplefilter("ignore")
    resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, expire)
    lib = ctypes.CDLL("/usr/lib/libsandbox.dylib")
    err = ctypes.c_char_p()
    if lib.sandbox_init(b"(version 1) (deny default)", 0, ctypes.byref(err)) != 0:
        raise RuntimeError("sandbox initialization failed")
    for op in (lambda: os.stat("/dev/null"), lambda: socket.socket().bind(("127.0.0.1", 0))):
        try:
            op()
        except PermissionError:
            continue
        raise RuntimeError("sandbox self-test failed")


def timed(seconds, fn, *args, default=None, phase="trial"):
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        try:
            return fn(*args)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except Expired:
        COUNTS[phase + "_timeout"] += 1
        return default
    except (Exception, SystemExit):
        return default


def arithmetic(text):
    # One task (#160) builds a string from integer operands and arithmetic
    # operators. Support this restricted expression language only.
    if not isinstance(text, str) or len(text) > 4096 or not re.fullmatch(r"[0-9 +*/()-]+", text):
        raise ValueError
    tree = ast.parse(text, mode="eval")
    if any(not isinstance(n, (ast.Expression, ast.Constant, ast.BinOp, ast.UnaryOp,
                              ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Pow,
                              ast.USub, ast.UAdd)) for n in ast.walk(tree)):
        raise ValueError
    return eval(compile(Guard().visit(tree), "<math>", "eval"), {"__builtins__": OPS})


def mul(x, y):
    if isinstance(x, (tuple, list, str, bytes)) and isinstance(y, int) and len(x) * y > 2_000_000:
        raise OverflowError
    if isinstance(y, (tuple, list, str, bytes)) and isinstance(x, int) and len(y) * x > 2_000_000:
        raise OverflowError
    if isinstance(x, int) and isinstance(y, int) and x.bit_length() + y.bit_length() > MAX_BITS:
        raise OverflowError
    return x * y


def power(x, y, *args):
    if not args and isinstance(x, int) and isinstance(y, int) and x.bit_length() * y > MAX_BITS:
        raise OverflowError
    return pow(x, y, *args)


def shift(x, y):
    if y > 2_000_000:
        raise OverflowError
    return x << y


OPS = {"_mul": mul, "_power": power, "_shift": shift}


class Guard(ast.NodeTransformer):
    """Keep resource guards on even when rerunning a survivor's actual spelling."""
    def visit_BinOp(self, n):
        self.generic_visit(n)
        fn = {ast.Mult: "_mul", ast.Pow: "_power", ast.LShift: "_shift"}.get(type(n.op))
        if not fn:
            return n
        callee = ast.copy_location(ast.Name(fn, ast.Load()), n)
        return ast.copy_location(ast.Call(callee, [n.left, n.right], []), n)


def build(src):
    try:
        t = ast.parse(src) if isinstance(src, str) else src
        guard = False
        for n in ast.walk(t):
            if isinstance(n, ast.Attribute) and n.attr.startswith("_"):
                raise ValueError
            if isinstance(n, ast.Name) and n.id.startswith("__"):
                raise ValueError
            if isinstance(n, ast.Import) and any(a.name not in MODULES and a.name != "sys" for a in n.names):
                raise ValueError
            if isinstance(n, ast.ImportFrom) and (n.level or n.module not in (*MODULES, "sys")
                    or any(a.name.startswith("_") for a in n.names)):
                raise ValueError
            if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Mult, ast.Pow, ast.LShift)):
                guard = True
        if guard:
            t = Guard().visit(copy.deepcopy(t))
        return compile(t, "<program>", "exec", dont_inherit=True)
    except (SyntaxError, ValueError, OverflowError, TypeError):
        return None


def run(code, text=""):
    if code is None:
        raise ValueError
    stdin = io.TextIOWrapper(io.BytesIO(text.encode()), encoding="utf-8")
    stdout = io.StringIO()
    stub = types.SimpleNamespace(stdin=stdin, setrecursionlimit=lambda _: None)

    def load(mod, *args):
        return stub if mod == "sys" else MODULES[mod]

    def read():
        line = stdin.readline()
        if not line:
            raise EOFError
        return line.rstrip("\r\n")

    def write(*values, **kw):
        print(*values, file=stdout, **kw)
        if stdout.tell() > 65536:
            raise OverflowError

    def stop(status=0):
        raise SystemExit(status)

    ns = {"__builtins__": dict(SAFE, **OPS, __import__=load, eval=arithmetic,
                              print=write, input=read, exit=stop, pow=power)}
    try:
        exec(code, ns)
    except SystemExit as exc:
        if exc.code not in (0, None):
            raise
    return ns, stdout


def check_he(program, entry, tests):
    ns, _ = run(program)
    if not callable(ns[entry]):
        return False
    if tests:
        random.seed(42)
        exec(tests, ns)
    return True


def output(program, text):
    return tuple(run(program, text)[1].getvalue().split())


def check_stdio(program, pairs):
    for x, y in pairs:
        if output(program, x) != tuple(y.split()):
            return False
    return True


def observe(program, entry, x):
    if entry:
        val = run(program)[0][entry](*copy.deepcopy(x))
        s = repr(val)
        if len(s) > 65536 or " at 0x" in s:
            raise ValueError
        return s
    return output(program, x)


def visible(source, entry, examples):
    """Blind stage: functions here have no withheld tests, reference or archive grades."""
    if entry:
        seeds = [tuple(ast.literal_eval(a) for a in n.args) for n in ast.walk(ast.parse(examples))
                 if isinstance(n, ast.Call) and getattr(n.func, "id", None) == entry]
        tests = build(examples)
        assert tests
        def check(p, seconds=.015):
            return timed(seconds, check_he, p, entry, tests, default=False, phase="public")
    else:
        seeds = [x for x, _ in examples]
        def check(p, seconds=.015):
            return timed(seconds, check_stdio, p, examples, default=False, phase="public")

    def probe(p, x):
        return timed(.015, observe, p, entry, x, phase="probe")

    def assess(text):
        t = perf_counter()
        code = build(text)
        ok = code is not None and check(code, .25)
        return code, dict(valid=code is not None, green=ok, ms=(perf_counter() - t) * 1000)

    original, initial = assess(source)
    attempted = bool(examples and not initial["green"] and original)
    # No search if the original is already green, or no executable input.
    stats, candidates, questions, signatures = search(
        source if attempted else "", check, seeds, probe, build, None if WIDE else LIMIT)
    pivot = best_pivot(signatures)
    choices = ([s[pivot] for s in signatures] if pivot is not None else [0] * len(candidates))
    reps = [choices.index(v) for v in dict.fromkeys(choices)]
    stats.update(attempted=attempted, representatives=reps)

    def locate(code, meta):
        t = perf_counter()
        index = project(questions, signatures, code, probe)
        meta.update(nearest=index, project_ms=1000 * (perf_counter() - t))
        start = perf_counter()
        v = probe(code, questions[pivot]) if pivot is not None and code else None
        meta.update(pivot=choices.index(v) if v in choices else 0, pivot_ms=1000 * (perf_counter() - start))
        return code, meta

    return dict(stats=stats, candidates=candidates, seeds=seeds, source=(original, initial),
                assess=lambda text: locate(*assess(text)))


def floats(exp):
    return isinstance(exp, float) or (isinstance(exp, (tuple, list)) and all(isinstance(x, float) for x in exp))


def close(out, exp, atol):
    if out == exp:
        return True
    if not atol and floats(exp):
        atol = 1e-6
    if not atol:
        return False
    if isinstance(exp, (list, tuple)):
        return isinstance(out, (tuple, list)) and len(out) == len(exp) and all(
            close(x, y, atol) for x, y in zip(out, exp))
    return isinstance(out, (int, float)) and abs(out - exp) <= atol + 1e-7 * abs(exp)


def grade_he(row, seeds):
    entry = row["entry"]
    ref = build(row["oracle"])
    tests = build(row["tests"])
    assert ref and tests
    # Never feed even identical labelled example inputs into the independent check.
    seen = set(map(repr, seeds))
    held = []
    for item in row["base"] + row["extra"]:
        key = repr(tuple(item))
        if key not in seen:
            held.append(item)
            seen.add(key)
    assert held

    def expectations():
        random.seed(42)
        fn = run(ref)[0][entry]
        return [fn(*copy.deepcopy(x)) if entry != "find_zero" else None for x in held]

    expected = timed(8, expectations, phase="reference")
    if expected is None:
        raise ValueError("reference exception")

    def independent(p):
        random.seed(42)
        fn = run(p)[0][entry]
        for inp, exp in zip(held, expected):
            out = fn(*copy.deepcopy(inp))
            if entry == "find_zero":
                if not abs(sum(c * math.pow(out, i) for i, c in enumerate(inp[0]))) <= row["atol"]:
                    return False
            elif not close(out, exp, row["atol"]):
                return False
        return True

    @functools.cache
    def replay(p):
        # The reference itself needs >2s on #139 (repeated giant factorials).
        seconds = 8 if entry == "special_factorial" else 2
        return verdict(seconds, independent, p,
                       pack=timed(1, check_he, p, entry, tests, default=False, phase="pack"))

    audit = dict(blind_n=len(held), ref=replay(ref),
                 ref_visible=timed(.25, check_he, ref, entry, build(row["examples"]), default=False))
    return replay, audit


def grade_apps(tests):
    @functools.cache
    def replay(p):
        return verdict(1, check_stdio, p, tests, pack=True)
    return replay, dict(blind_n=len(tests))


def verdict(seconds, fn, *args, pack):
    start = COUNTS["blind_timeout"]
    passed = timed(seconds, fn, *args, default=False, phase="blind")
    return dict(blind=passed, pack=pack, timed_out=COUNTS["blind_timeout"] > start)


def decide(entry, source, examples, texts):
    d = visible(source, entry, examples)
    answers = {k: d["assess"](text) for k, text in texts.items()}
    return d, answers


def finish(d, answers, replay, payloads):
    def scored(p, meta):
        return {**meta, **replay(p)}
    a = {k: dict(scored(p, meta), out=payloads[k]["out"], original=payloads[k]["original"])
         for k, (p, meta) in answers.items()}
    return dict(stats=d["stats"], source=scored(*d["source"]), answers=a,
                local=[replay(p) for p in d["candidates"]])


def evaluate(row):
    t = perf_counter()
    if "entry" in row:
        pp = row["predictions"]
        d, answers = decide(row["entry"], row["source"], row["examples"],
                            {k: v["code"] for k, v in pp.items()})
        elapsed = perf_counter() - t
        replay, audit = grade_he(row, d["seeds"])
        groups = [finish(d, answers, replay, pp)]
    else:
        work = []
        for pair in row["samples"]:
            pp = {k: pair[k] for k in ("a", "b", "c") if pair[k]}
            # Search and pick addresses without any of the alternatives' verdicts.
            d, answers = decide(None, pp["a"]["code"], row["examples"],
                                {k: v["code"] for k, v in pp.items() if k != "a"})
            a, ameta = d["source"]
            answers["a"] = (a, dict(ameta, nearest=0, pivot=0, project_ms=0, pivot_ms=0))
            work.append((d, answers, pp))
        elapsed = perf_counter() - t
        replay, audit = grade_apps(row["tests"])
        groups = [finish(d, answers, replay, pp) for d, answers, pp in work]
    return dict(id=row["id"], prompt=row["prompt"], kind=row["kind"], groups=groups, **audit,
                selection_ms=elapsed * 1000, replay_ms=(perf_counter() - t - elapsed) * 1000,
                counts=dict(COUNTS))


if __name__ == "__main__":
    seal()
    print(json.dumps(evaluate(json.load(sys.stdin))))
