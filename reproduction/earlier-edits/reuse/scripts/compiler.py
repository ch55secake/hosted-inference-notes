"""Only verified compiler packages. Only generated files. No network or project code."""

import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path

from base import ROOT, VERSIONS, f
from checker import RULE, binary, files, stamp

INFO = "cache.tsbuildinfo"
PACKAGES = json.loads((ROOT / "scripts/packages.json").read_bytes())


def safe():
    if not (
        __debug__
        and sys.flags.isolated
        and sys.dont_write_bytecode
        and sys.platform == "darwin"
    ):
        raise SystemExit("Use python3 -ISB on macOS")
    if not Path("/usr/bin/sandbox-exec").is_file():
        raise SystemExit("sandbox-exec required")


@contextmanager
def compiler(ver):
    safe()
    assert ver in VERSIONS
    if ver == "local":
        yield (str(binary(os.environ["HIN_COMPILER"])),)
        return
    meta = PACKAGES[ver]
    pkg = Path(os.environ["HIN_TS_ROOT"]) / (ver + ".tgz")
    assert not pkg.is_symlink() and pkg.is_file() and pkg.stat().st_size == meta["size"]
    raw = pkg.read_bytes()
    assert base64.b64encode(hashlib.sha512(raw).digest()).decode() == meta["sha512"]
    native = ver.startswith("7.")
    with tempfile.TemporaryDirectory(prefix="hin-tools-", dir="/private/tmp") as folder:
        root = Path(folder)
        assert root.resolve() == root
        with tarfile.open(mode="r:gz", fileobj=io.BytesIO(raw)) as tar:
            for member in tar:
                m = re.fullmatch(
                    r"package/lib/(lib(?:\.[a-z0-9]+)*\.d\.ts|tsc|_?tsc\.js)",
                    member.name,
                )
                if not m:
                    continue
                dest = root / m[1]
                assert (
                    member.isfile() and not dest.exists() and member.size < 31_000_000
                )
                dest.write_bytes(tar.extractfile(member).read())
                dest.chmod(0o500 if dest.name == "tsc" else 0o400)
        expected = 108 if ver in ("7.0.2", "6.0.3") else 116
        assert len(list(root.glob("lib*.d.ts"))) == expected
        if native:
            argv = (str(root / "tsc"),)
        else:
            node = Path(os.environ["HIN_NODE"]).resolve(strict=True)
            argv = (str(node), str(root / "tsc.js"))
        yield argv


@contextmanager
def copy():
    with tempfile.TemporaryDirectory(prefix="hin-reuse-", dir="/private/tmp") as folder:
        root = Path(folder)
        assert root.resolve() == root
        yield root


def install(root, data):
    for name, text in f.validator(data).items():
        path = root / name
        if not path.exists() or path.read_bytes() != text.encode():
            path.write_bytes(text.encode())
    assert files(root) == data


def run(tool, root, inc):
    folder = str(root)
    args = [
        "/usr/bin/sandbox-exec",
        "-DUSERHOME=" + str(Path.home()),
        "-DCOPY=" + folder,
        "-f",
        str(RULE.resolve()),
        *tool,
        "--pretty",
        "false",
        "--project",
        f.CONFIG,
    ]
    if inc:
        args += ["--incremental", "--tsBuildInfoFile", INFO]
    env = dict(
        HOME=folder,
        PATH="/usr/bin:/bin",
        TMPDIR=folder,
        LC_ALL="C",
        GOMAXPROCS="2",
        NO_COLOR="1",
        GOTELEMETRY="off",
    )
    p = subprocess.run(
        args,
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=10,
    )
    out = p.stdout + p.stderr
    ok = p.returncode == 0
    assert (ok and not out) or (
        p.returncode in (1, 2)
        and b"error TS2322:" in out
        and out.count(b"error TS") == 1
    ), (p.returncode, f.digest(out))
    assert (root / INFO).is_file() == inc
    return p.returncode, out


def check(tool, state, seed=None, prime=False):
    """Cold or primed project in a new directory. Always require the fixture verdict."""
    begin = stamp()
    assert not (prime and seed)
    state = f.validator(state)
    with copy() as root:
        install(root, state)
        if seed is not None:
            assert isinstance(seed, bytes) and 0 < len(seed) < 200000
            (root / INFO).write_bytes(seed)
        status, out = run(tool, root, prime or seed is not None)
        assert files(root) == state
        assert (status == 0) == f.accepts(state)
        info = (root / INFO).read_bytes() if prime else None
    return dict(
        begin=begin,
        end=stamp(),
        ok=status == 0,
        version=f.identity(state),
        diagnostic=f.digest(out),
    ), info
