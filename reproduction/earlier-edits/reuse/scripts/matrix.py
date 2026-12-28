"""Clean, incremental and transferred compiler state compared on all fixed transitions."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import FORMS, LIBS, VERSIONS, f, inputs, shape, transitions
from compiler import INFO, compiler, copy, files, install, run


def trial(tool, ver, lib, form):
    shape(form)
    states = [inputs(lib, i) for i in range(6)]
    tests = transitions(ver)
    fresh = {}
    for idx in sorted({x for pair in tests for x in pair}):
        with copy() as work:
            install(work, states[idx])
            r = run(tool, work, False)
            assert (r[0] == 0) == f.accepts(states[idx]) and files(work) == states[idx]
            fresh[idx] = r
    for a, b in tests:
        with copy() as work:
            install(work, states[a])
            first = run(tool, work, True)
            assert first == fresh[a]
            info = (work / INFO).read_bytes()
            install(work, states[b])
            actual = run(tool, work, True)
            assert files(work) == states[b]
        frozen = ver == "7.1.2"
        pairs = [("inplace", actual)]
        if frozen:
            with copy() as work:
                install(work, states[b])
                (work / INFO).write_bytes(info)
                replay = run(tool, work, True)
                assert files(work) == states[b]
                pairs.append(("relocated", replay))
        for use, res in pairs:
            z = dict(
                build=ver,
                library=lib,
                form=form,
                start=a,
                end=b,
                context=use,
                seed_bytes=len(info),
                status=res[0],
                prior=first[0],
                reference=fresh[b][0],
                matches=res == fresh[b],
                unchanged=res == first,
                observed=f.digest(res[1]),
                expected=f.digest(fresh[b][1]),
                old=f.digest(first[1]),
            )
            if frozen:
                assert z["matches"]
            yield z


def main(keys):
    for ver in keys or VERSIONS:
        with compiler(ver) as tool:
            for form in FORMS:
                for lib in LIBS:
                    rows = list(trial(tool, ver, lib, form))
                    for r in rows:
                        print(
                            json.dumps(r, sort_keys=True, separators=(",", ":")),
                            flush=True,
                        )
                    print(
                        ver,
                        form,
                        lib,
                        sum(x["matches"] for x in rows),
                        "of",
                        len(rows),
                        "exact",
                        file=sys.stderr,
                        flush=True,
                    )


if __name__ == "__main__":
    main(sys.argv[1:])
