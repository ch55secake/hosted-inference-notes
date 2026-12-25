"""Public inputs, retrieval and scoring rules. No checkout or code execution.

Adapted from the local 'One missing import' experiment. With a cache path,
only read. Without one, fetch pinned archives into memory. The matching
experiment never calls a model or sends a question anywhere.
"""
import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import io
import json
import math
import re
import tarfile
from urllib.request import urlopen
import warnings

import tiktoken

PIN = "f594a22b55ef5303ab68ff19399a573d2345dda7"
BASE = f"https://raw.githubusercontent.com/ScalingIntelligence/proactive-compute/{PIN}/proactive/benchmarks/"
REF = re.compile(r'(?<![\w.-])((?:[\w.-]+/)*[\w.-]+\.py)\b[`\'"]?(?:\s*[:,#(]\s*(?:lines?|L)?\s*(\d+))?', re.I)
ENC = tiktoken.get_encoding("o200k_base")


def tokens(s):
    return len(ENC.encode_ordinary(s))


def load(cache):
    def fetch(name, url):
        if cache:
            return (cache / name).read_bytes()
        with urlopen(url, timeout=90) as f:
            return f.read()

    manifest = fetch(PIN + "-repos", BASE + "corpora.tsv").decode().splitlines()
    rows = fetch(PIN + "-questions", BASE + "sweqa_pro/v1/questions.jsonl").splitlines()

    def repository(line):
        _, name, url, rev = line.split("\t")
        slug = url.removeprefix("https://github.com/").removesuffix(".git")
        data = fetch(rev + ".tar.gz", f"https://codeload.github.com/{slug}/tar.gz/{rev}")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            src = {m.name.split("/", 1)[1]: archive.extractfile(m).read().decode(errors="ignore").splitlines()
                   for m in archive if m.isfile() and m.name.endswith(".py")}
        return name, (rev, src)

    with ThreadPoolExecutor(4) as pool:
        repos = dict(pool.map(repository, [s for s in manifest if s.startswith("sweqa_pro\t")]))
    assert (len(repos), len(rows)) == (14, 140)
    # Keep answers away from the packing code. Plan even the unscorable questions.
    tasks, answers = [], []
    for row in rows:
        q = json.loads(row)
        assert q["meta"]["commit_id"] == repos[q["ctx_id"]][0]
        tasks.append((q["ctx_id"], q["question"]))
        answers.append(q["gold"])
    return repos, tasks, answers


def locations(src, answer):
    out = set()
    for ref, num in REF.findall(answer):
        if num:
            paths = [ref] if ref in src else [p for p in src if p.endswith("/" + ref)]
            if len(paths) == 1 and 1 <= int(num) <= len(src[paths[0]]):
                out.add((paths[0], int(num)))
    return out


def terms(s):
    raw = re.findall("[A-Za-z_][a-zA-Z_0-9]*", s)
    split = re.sub("([a-z0-9])([A-Z])", r"\1 \2", s).replace("_", " ")
    return [v.lower() for v in raw + re.findall("[A-Za-z]+", split) if len(v) > 2]


def implementation(path):
    parts = path.lower().split("/")
    return not (set(parts[:-1]) & {"test", "tests", "testsuite", "examples", "docs", "benchmarks"}
                or re.search(r"^test_|_(?:test|tests)\.py$", parts[-1]))


def project(lines):
    """Display copy only: preserve offsets, remove comments and docstring lines."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse("\n".join(lines))
    except (SyntaxError, ValueError):
        return lines, None
    out, literal = list(lines), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            literal.update(range(node.lineno - 1, node.end_lineno))
        if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) or not node.body:
            continue
        doc = node.body[0]
        if isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant) and isinstance(doc.value.value, str):
            i, j = doc.lineno - 1, doc.end_lineno
            if not lines[i].encode()[:doc.col_offset].strip() and not lines[j-1].encode()[doc.end_col_offset:].strip():
                out[i:j] = [""] * (j-i)
    for i, line in enumerate(out):
        if i not in literal and (not line.strip() or line.lstrip().startswith("#")):
            out[i] = ""
    return out, tree


def edges(src, trees):
    """Undirected, cheap proxies: internal imports and unique definitions used by name."""
    modules, definitions, uses = {}, {}, {}
    for path, tree in trees.items():
        name = path[:-3].replace("/", ".").removesuffix(".__init__")
        modules[name] = path
        if name.startswith("src."):
            modules[name[4:]] = path
        if tree:
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    definitions.setdefault(node.name, set()).add(path)
    dep, refs = set(), Counter()
    for path, tree in trees.items():
        if not tree:
            continue
        ids = set()
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                parts = path.split("/")[:-node.level] if node.level else []
                base = ".".join(parts + ([node.module] if node.module else []))
                names = [base] + [base + "." + a.name for a in node.names]
            elif isinstance(node, ast.Name):
                ids.add(node.id)
            elif isinstance(node, ast.Attribute):
                ids.add(node.attr)
            for name in names:
                other = modules.get(name)
                if other and other != path:
                    dep.add(tuple(sorted((path, other))))
        uses[path] = ids
    for path, ids in uses.items():
        for name in ids:
            choices = definitions.get(name)
            if len(name) >= 4 and choices and len(choices) == 1 and path not in choices:
                refs[tuple(sorted((path, next(iter(choices)))))] += 1
    graph = {p: {} for p in src}
    for p, q in sorted(dep | set(refs)):
        graph[p][q] = graph[q][p] = 3 * ((p, q) in dep) + min(refs[p, q], 3)
    return graph


class Index:
    def __init__(self, src):
        self.src, self.slim, self.weights = src, {}, {}
        df, blocks, trees = Counter(), [], {}
        for path, lines in src.items():
            self.slim[path], trees[path] = project(lines)
            for i in range(0, len(lines), 40):
                j = min(i+48, len(lines))
                tf = Counter(terms(path + "\n" + "\n".join(lines[i:j])))
                blocks.append(((path, i, j), tf, tf.total()))
                df.update(tf.keys())
                if j == len(lines):
                    break
        self.graph = edges(src, trees)
        avg = sum(n for _, _, n in blocks)/len(blocks)
        self.blocks = [b for b, _, _ in blocks]
        self.postings = {}
        for i, (_, tf, n) in enumerate(blocks):
            k = 1.2*(.25 + .75*n/avg)
            for term, count in tf.items():
                idf = math.log((len(blocks)+1)/(df[term]+.5))
                self.postings.setdefault(term, []).append((i, idf*2.2*count/(k+count)))

    def rank(self, query):
        scores = [0.] * len(self.blocks)
        for term in sorted(set(terms(query))):
            for i, weight in self.postings.get(term, ()):
                scores[i] += weight
        return [self.blocks[i] for i in sorted(range(len(scores)), key=scores.__getitem__, reverse=True)]

    def cost(self, block, slim=False, fixed=False):
        key = (block, slim, fixed)
        if key not in self.weights:
            path, i, j = block
            text = (self.slim if slim else self.src)[path]
            # Every fixed block starts with a digit and ends in a newline so
            # the tokenizer cannot merge across a join. Keep the older ledger
            # for the independent replications of the two published editions.
            header = f"{i+1}-{j} --- {path} ---\n" if fixed else f"\n--- {path} : {i+1}-{j} ---\n"
            self.weights[key] = tokens(header + "\n".join(text[i:j]) + "\n")
        return self.weights[key]

    def mixed(self, rank, cap, slim=False):
        seen = set()
        for path, i, j in rank:
            if path in seen or (slim and not implementation(path)):
                continue
            full = (path, 0, len(self.src[path]))
            if self.cost(full, slim) <= cap//4:
                seen.add(path)
                yield full
            else:
                yield path, i, j

    def pack(self, units, budget, slim=False):
        out = []
        for b in units:
            n = self.cost(b, slim)
            if n <= budget:
                out.append(b)
                budget -= n
            if budget < 8:
                break
        return out
