# /// script
# requires-python = ">=3.12"
# dependencies = ["nodejs-wheel==22.14.0"]
# ///
"""A counterexample: legal stand-ins cannot always give short lossless answers.

Fixed, nonadaptive lower-bound probes are threshold tests. Compute the best
possible pass rate with k such tests, even giving the merger the full real
catalog. Release identifiers are real; catalogs and predicates are synthetic.
"""

import base64
from functools import cache
from hashlib import sha512
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen

URL = "https://registry.npmjs.org/semver/-/semver-7.8.6.tgz"
SRI = "9lpSSU4Mly3mrtruwLs1eLK6+gzbzqeBFwRNjIjE+9LuDpWdYctrQlQ3ej1Ilgi7gknpsTRnPoLP8DpCHqHIJw=="
VERSIONS = ("4.68.9 4.69.0 4.69.1 4.69.2 4.69.3 4.70.0 4.70.1 4.70.2 4.71.0 "
            "4.71.1 5.0.0 5.0.1 5.0.2 5.0.3 5.0.4 5.1.0 5.2.0 5.2.1").split()

CHECK = r"""
const semver = require('./package');
const versions = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const n = versions.length;
const lower = versions.map(v => '>='+v).concat(['>'+versions[n-1]]);
const upper = ['<'+versions[0]].concat(versions.map(v => '<='+v));
const sets = [[], versions];
for (let i=0; i<n; ++i) {
  sets.push([versions[i]], versions.slice(0,i+1), versions.filter((_,j) => j !== i));
}
const norm = s => versions.indexOf(s)+1;
console.log(JSON.stringify({
  sorted: semver.sort(versions.slice()),
  records: sets.map(s=>({
    catalog:s.map(norm), top:norm(semver.maxSatisfying(s,"*")),
    lower:lower.map(p=>norm(semver.maxSatisfying(s,p))),
    upper:upper.map(p=>norm(semver.maxSatisfying(s,p)))
  }))
}));
"""


def verify(root):
    package = root/"semver-7.8.6.tgz"
    if not package.exists():
        package.write_bytes(urlopen(URL, timeout=30).read())
    raw = package.read_bytes()
    assert base64.b64encode(sha512(raw).digest()).decode() == SRI
    with TemporaryDirectory(dir=root) as tmp:
        with tarfile.open(fileobj=io.BytesIO(raw)) as files:
            files.extractall(tmp,filter="data")
        proc = subprocess.run([shutil.which("node"), "-e", CHECK], text=True,
                              input=json.dumps(VERSIONS), cwd=tmp, check=True, capture_output=True)
    check = json.loads(proc.stdout)
    assert check["sorted"] == VERSIONS
    n = len(VERSIONS)
    for r in check["records"]:
        top = max(r["catalog"],default=0)
        assert top == r["top"]
        assert r["lower"] == [top if top >= i else 0 for i in range(1,n+2)]
        assert r["upper"] == [max((j for j in r["catalog"] if j<=i),default=0)
                              for i in range(n+1)]
    return len(check["records"]) * (2*(n+1)+1)


def optimum(weights):
    """Independent uniform lower thresholds; weights[j] is mass of catalog maximum j."""
    n = len(weights)-1

    @cache
    def loss(lo,hi):
        # Unknown lower cutoff is in {lo+1, ..., hi}. A max j within
        # that interval leaves j-lo possible successes and hi-j failures.
        return sum(weights[j]*min(j-lo,hi-j) for j in range(lo+1,hi))

    @cache
    def best(end, cells):
        if cells == 1:
            return loss(0,end), ()
        return min((best(j,cells-1)[0]+loss(j,end), best(j,cells-1)[1]+(j,))
                   for j in range(cells-1,end))

    count = (n+1)*sum(weights)
    out = {}
    for k in range(n+1):
        errors, cuts = best(n+1,k+1)
        # Verify the maximizing lookup without the interval-loss formula.
        mistakes = 0
        for j,w in enumerate(weights):
            by_answer = {}
            for i in range(1,n+2):
                msg = tuple(p if i<=p else 0 for p in cuts)
                by_answer.setdefault(msg,[0,0])[int(i<=j)] += w
            mistakes += sum(min(cell) for cell in by_answer.values())
        assert mistakes == errors and (errors == 0) == (k == n)
        out[k] = {"probe_max_indices":cuts, "wrong_weight":errors,
                  "total_weight":count, "optimal_pct":round(100*(count-errors)/count,6)}
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    assert root.is_dir()
    n = len(VERSIONS)
    stats = dict(versions=VERSIONS, semver_calls_checked=verify(root), catalogs=2**n,
                 uniform_top=optimum([1]*(n+1)),
                 uniform_subset=optimum([1]+[2**i for i in range(n)]))
    for k in (0,1,2,4,8,16,18):
        print(k,*[stats[t][k]["optimal_pct"] for t in ("uniform_top","uniform_subset")])
    Path(__file__).with_suffix(".json").write_text(json.dumps(stats,indent=2)+"\n")
