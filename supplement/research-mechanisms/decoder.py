"""Finite, deterministic list decoder. No labels apart from the visible tests."""
import ast
from collections import Counter
from copy import copy
import itertools
import re
from time import perf_counter

LIMIT = 192
PROBES = 32

SWAPS = {
    ast.Lt: (ast.LtE, ast.Gt, ast.GtE, ast.Eq),
    ast.Gt: (ast.GtE, ast.Lt, ast.LtE, ast.Eq),
    ast.LtE: (ast.Lt, ast.GtE, ast.Gt, ast.Eq),
    ast.GtE: (ast.Gt, ast.LtE, ast.Lt, ast.Eq),
    ast.Eq: (ast.NotEq, ast.Gt, ast.Lt, ast.LtE, ast.GtE),
    ast.NotEq: (ast.Eq, ast.Gt, ast.Lt, ast.LtE, ast.GtE),
    ast.In: (ast.NotIn,), ast.NotIn: (ast.In,),
    ast.Is: (ast.IsNot,), ast.IsNot: (ast.Is,),
    ast.And: (ast.Or,), ast.Or: (ast.And,),
    ast.Add: (ast.Sub, ast.Mult), ast.Sub: (ast.Add, ast.Mult),
    ast.Mult: (ast.Add, ast.Sub, ast.FloorDiv), ast.Mod: (ast.FloorDiv, ast.Div),
    ast.Div: (ast.FloorDiv, ast.Mult, ast.Mod), ast.FloorDiv: (ast.Div, ast.Mod, ast.Mult),
    ast.BitAnd: (ast.BitOr, ast.BitXor), ast.BitOr: (ast.BitAnd, ast.BitXor),
    ast.BitXor: (ast.BitOr, ast.BitAnd), ast.LShift: (ast.RShift,), ast.RShift: (ast.LShift,),
}
DUALS = dict(itertools.chain.from_iterable(((a, b), (b, a)) for a, b in [
    ("min", "max"), ("all", "any"), ("upper", "lower"), ("ceil", "floor"),
    ("startswith", "endswith"), ("islower", "isupper"), ("sort", "reverse"),
    ("isalpha", "isdigit"), ("lstrip", "rstrip"), ("index", "count"),
]))


def name(identifier):
    return ast.Name(id=identifier, ctx=ast.Load())


def substitutions(n, variables):
    """(priority, edit class, replacement). Priority zero is the cheap baseline."""
    if isinstance(n, (ast.BinOp, ast.BoolOp, ast.Compare, ast.AugAssign)):
        for ix, op in enumerate(n.ops if isinstance(n, ast.Compare) else [n.op]):
            for repl in SWAPS.get(type(op), ()):
                node = copy(n)
                if isinstance(n, ast.Compare):
                    node.ops = n.ops[:ix] + [repl()] + n.ops[ix + 1:]
                else:
                    node.op = repl()
                yield 0, "operator", node
    if isinstance(n, ast.Constant):
        x = n.value
        if isinstance(x, bool):
            yield 0, "bool", ast.Constant(not x)
        elif type(x) is int:
            for y in dict.fromkeys([x - 1, x + 1, 0, 1, 2, -1]):
                if x != y:
                    yield 0, "integer", ast.Constant(y)
        elif x in ("", " "):
            yield 1, "separator", ast.Constant(" " if x == "" else "")
    if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
        if n.id in DUALS:
            yield 0, "dual", name(DUALS[n.id])
        if n.id in variables:
            for other in variables:
                if other != n.id:
                    yield 1, "variable", name(other)
    if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and n.attr in DUALS:
        node = copy(n)
        node.attr = DUALS[n.attr]
        yield 0, "dual", node
    if isinstance(n, ast.UnaryOp):
        yield 0, "unary", n.operand
    if isinstance(n, ast.BinOp):
        yield 1, "drop-side", n.left
        yield 1, "drop-side", n.right
        if isinstance(n.op, (ast.Sub, ast.Div, ast.FloorDiv, ast.Mod)):
            yield 1, "swap", ast.BinOp(n.right, n.op, n.left)
        if isinstance(n.op, ast.Sub):
            yield 1, "abs", ast.Call(name("abs"), [n], [])
    if isinstance(n, ast.BoolOp):
        for v in n.values:
            yield 1, "drop-side", v
    if isinstance(n, ast.IfExp):
        yield 1, "swap", ast.IfExp(n.test, n.orelse, n.body)
    if isinstance(n, ast.If):
        node = copy(n)
        node.test = ast.UnaryOp(ast.Not(), n.test)
        yield 1, "invert", node
    if isinstance(n, ast.Call):
        if len(n.args) == 1 and not n.keywords and isinstance(n.func, ast.Name) and n.func.id not in {"print", "input"}:
            yield 1, "unwrap", n.args[0]
        if len(n.args) == 2:
            node = copy(n)
            node.args = n.args[::-1]
            yield 2, "swap", node
    if isinstance(n, (ast.Expr, ast.AugAssign, ast.Return, ast.Continue, ast.Break, ast.If)):
        yield 2, "skip", ast.Pass()
    if isinstance(n, (ast.Name, ast.Call, ast.BinOp, ast.Subscript)):
        if isinstance(n, ast.Name) and n.id not in variables:
            return
        if isinstance(n, (ast.Name, ast.Subscript)) and not isinstance(n.ctx, ast.Load):
            return
        for op in (ast.Add, ast.Sub):
            yield 2, "shift", ast.BinOp(n, op(), ast.Constant(1))
        yield 2, "negative", ast.UnaryOp(ast.USub(), n)
        yield 2, "negate", ast.UnaryOp(ast.Not(), n)


def edits(tree):
    """Change one slot, including slots inside a larger expression; roll it back."""
    variables = sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
                       | {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)})
    slots = [[], [], []]
    for parent in ast.walk(tree):
        for field, val in ast.iter_fields(parent):
            if field in {"annotation", "returns", "ctx", "decorator_list"}:
                continue
            for j, n in enumerate(val if isinstance(val, list) else [val]):
                if not isinstance(n, (ast.stmt, ast.expr)):
                    continue
                for priority, label, repl in substitutions(n, variables):
                    slots[priority].append((parent, field, j, n, repl, label))
    for level, group in enumerate(slots):
        for parent, field, j, n, repl, label in group:
            children = getattr(parent, field)
            repl = ast.fix_missing_locations(ast.copy_location(copy(repl), n))
            if isinstance(children, list):
                children[j] = repl
            else:
                setattr(parent, field, repl)
            try:
                yield level, label, tree
            finally:
                if isinstance(children, list):
                    children[j] = n
                else:
                    setattr(parent, field, n)


def neighbors(x, depth=0):
    if isinstance(x, bool):
        yield not x
    elif isinstance(x, (int, float)):
        for new in (x - 1, x + 1, 0, 1, -x):
            if new != x:
                yield type(x)(new)
    elif isinstance(x, (list, tuple, str)):
        if x:
            yield x[::-1]
            yield x[:-1]
            yield x[1:]
            yield x[:1] + x
            yield x + x[-1:]
        if isinstance(x, str):
            yield x.swapcase()
        elif depth < 2:
            for j in range(min(len(x), 4)):
                for y in neighbors(x[j], depth + 1):
                    yield x[:j] + type(x)([y]) + x[j + 1:]


def around(seed):
    if isinstance(seed, str):  # standard input
        for match in re.finditer(r"(?<!\S)-?\d{1,5}(?!\S)", seed):
            for y in neighbors(int(match[0])):
                yield seed[:match.start()] + str(y) + seed[match.end():]
    else:
        for j, arg in enumerate(seed):
            for y in neighbors(arg):
                yield seed[:j] + (y,) + seed[j + 1:]


def challenges(seeds):
    seen = {repr(s) for s in seeds}
    # Interleave different starting examples, without reading any expected outputs.
    streams = [iter(around(s)) for s in seeds[:12]]
    while streams:
        for stream in streams.copy():
            challenge = next(stream, None)
            if challenge is None:
                streams.remove(stream)
            elif repr(challenge) not in seen:
                seen.add(repr(challenge))
                yield challenge


def search(source, check, seeds, probe, build, limit=LIMIT):
    """check(code) is the visible judge. probe(code,x) gives an unlabelled value.

    Return the list, behavioral signatures, and accounting. No generator or
    reference solution is supplied. Budget exhaustion makes the radius finite.
    """
    start = perf_counter()
    candidates, levels, labels, cost, seen = [], [], [], [], set()
    stats = dict(tried=0, simple=0, cutoff=False, first_ms=None, simple_ms=None)
    try:
        tree = ast.parse(source)
        if len(list(ast.walk(tree))) > 600:
            raise ValueError
    except (SyntaxError, ValueError):
        tree = ast.parse("")
    for level, label, changed in edits(tree):
        if level and stats["simple_ms"] is None:
            stats["simple_ms"] = 1000 * (perf_counter() - start)
        if stats["tried"] == limit:
            stats["cutoff"] = True
            break
        stats["tried"] += 1
        stats["simple"] += int(level == 0)
        program = build(changed)
        if not program or not check(program):
            continue
        # Reparse and actually run the portable source spelling
        # before counting it; deduplicate syntactically identical survivors.
        text = ast.unparse(changed)
        if text in seen:
            continue
        seen.add(text)
        program = build(text)
        if not program or not check(program):
            continue
        candidates.append(program)
        levels.append(level)
        labels.append(label)
        cost.append(1000 * (perf_counter() - start))
    stats.update(n=len(candidates), first_ms=cost[0] if cost else None,
                 simple_n=levels.count(0), labels=labels, search_ms=1000 * (perf_counter() - start))
    # A singleton needs no probes. Keep only columns separating the survivors.
    questions = []
    signatures = [[] for _ in candidates]
    attempted = 0
    if len(candidates) > 1:
        for x in itertools.islice(challenges(seeds), PROBES):
            attempted += 1
            column = [probe(program, x) for program in candidates]
            if len(set(column)) == 1:
                continue
            questions.append(x)
            for s, value in zip(signatures, column):
                s.append(value)
    stats.update(classes=len({tuple(s) for s in signatures}), probes=attempted,
                 splits=len(questions), total_ms=1000 * (perf_counter() - start))
    return stats, candidates, questions, signatures


def project(questions, signatures, program, probe):
    """Nearest behavioral codeword to a rejected generation. Ties: grammar order."""
    if not questions or program is None:
        return 0
    votes = [probe(program, x) for x in questions]
    return min(range(len(signatures)), key=lambda i: sum(v != w for v, w in zip(votes, signatures[i])))


def best_pivot(signatures):
    """Maximum number of separated pairs, no expected output required."""
    if not signatures or not signatures[0]:
        return None
    return min(range(len(signatures[0])),
               key=lambda j: sum(n * n for n in Counter(s[j] for s in signatures).values()))
