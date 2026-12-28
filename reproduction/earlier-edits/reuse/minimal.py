"""Small local regression control. Supply the path to an installed, trusted tsc.

Create a two-file project, prime incremental information, change one digit in
one file and compare the next incremental result with a fresh check. No project
path or source text is accepted. Does not need the companion research files.
"""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

CONFIG = {
    "compilerOptions": dict(
        target="ES2022",
        module="ESNext",
        lib=["ES2022"],
        strict=True,
        noEmit=True,
        skipLibCheck=True,
        types=[],
    ),
    "files": ["rate.ts", "contract.ts"],
}


def inputs(n, module):
    definition = ("export " if module else "") + f"const rate = {n} as const\n"
    use = (
        "import { rate } from './rate'\n" if module else ""
    ) + "const agreed: 1 = rate\n"
    return {
        "rate.ts": definition,
        "contract.ts": use,
        "tsconfig.json": json.dumps(CONFIG) + "\n",
    }


def command(root, tool, incremental):
    cmd = [*tool, "--pretty", "false", "--project", "tsconfig.json"]
    if incremental:
        cmd.extend(["--incremental", "--tsBuildInfoFile", "session.tsbuildinfo"])
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
    env.update(
        HOME=str(root), TMPDIR=str(root), GOTELEMETRY="off", NO_COLOR="1", LC_ALL="C"
    )
    result = subprocess.run(
        cmd,
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=25,
    )
    data = result.stdout + result.stderr
    if result.returncode == 0 and not data:
        return True, data
    if (
        result.returncode in (1, 2)
        and data.count(b"error TS") == 1
        and b"error TS2322:" in data
    ):
        return False, data
    raise RuntimeError(
        "Unexpected compiler output. Check the compiler path and options."
    )


def pair(tool, initial, module):
    a = inputs(initial, module)
    b = inputs(3 - initial, module)
    assert [k for k in a if a[k] != b[k]] == ["rate.ts"]
    with tempfile.TemporaryDirectory(prefix="check-control-") as folder:
        root = Path(folder)
        for name, text in a.items():
            (root / name).write_bytes(text.encode())
        pre = command(root, tool, True)
        if not (root / "session.tsbuildinfo").is_file() or pre[0] != (initial == 1):
            raise RuntimeError("Could not establish the base check.")
        (root / "rate.ts").write_bytes(b["rate.ts"].encode())
        reuse = command(root, tool, True)
        fresh = command(root, tool, False)
        if fresh[0] != (initial == 2) or not all(
            (root / k).read_bytes() == t.encode() for k, t in b.items()
        ):
            raise RuntimeError("Fresh reference or final inputs changed.")
    return pre, reuse, fresh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "compiler",
        help="Trusted compiler executable, or a tsc.js entry point with --node",
    )
    parser.add_argument(
        "--node", help="Node executable for a JavaScript tsc.js entry point"
    )
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Keep Python assertions enabled.")
    if args.node:
        tool = [
            str(Path(args.node).resolve(strict=True)),
            str(Path(args.compiler).resolve(strict=True)),
        ]
    else:
        exe = shutil.which(args.compiler)
        if not exe:
            raise SystemExit("Compiler executable not found.")
        tool = [str(Path(exe).resolve())]
    print("Fixture   Edit   Base    Reused  Fresh   Agreement")
    mismatches = 0
    for module in (False, True):
        for initial in (1, 2):
            pre, reuse, fresh = pair(tool, initial, module)
            tag = "module" if module else "global"
            label = ["pass" if v[0] else "TS2322" for v in (pre, reuse, fresh)]
            print(
                f"{tag:9} {initial}→{3 - initial}    {label[0]:7} {label[1]:7} {label[2]:7} {reuse == fresh}"
            )
            mismatches += int(reuse != fresh)
    print(mismatches, "of 4 comparisons disagree.")
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
