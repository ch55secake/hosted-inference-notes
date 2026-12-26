# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf==1.26.5"]
# ///
"""Build the independent frontier volume, portable supplement and manuscript sources."""
import argparse
from hashlib import sha256
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import build
from package_sources import package, rebuild, unpack
from supplement.verify_frontier import STUDIES, source
from verify_volume import verify_binding

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "preprints"
BOUND = ROOT / "pdf/frontier-coding-agents.pdf"
BUNDLE = ROOT / "downloads/frontier-coding-agents.zip"
TITLE = "Hosted Inference Notes · Frontier coding agents"
SUPPORT = ROOT / "frontier-files.txt"
DIST = ROOT / "dist/frontier-manuscripts"


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def support():
    """Use the reviewed inventory. Do not collect local caches or untracked files."""
    names = SUPPORT.read_text().splitlines()
    allowed = {"supplement/research-" + name for v in STUDIES.values() for name in v}
    assert names == sorted(set(names))
    assert {str(Path(s).parent) for s in names} == allowed
    for name in names:
        f = ROOT / name
        assert f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(ROOT)
        yield f


def release(inputs, manuscripts):
    content = {f.relative_to(ROOT).as_posix(): f.read_bytes() for f in inputs}
    content.update({"manuscripts/" + key: value for key, value in manuscripts.items()})
    content["SHA256SUMS"] = "".join(
        f"{sha256(body).hexdigest()}  {name}\n" for name, body in sorted(content.items())
    ).encode()
    out = io.BytesIO()
    with ZipFile(out, "w") as archive:
        for name, data in sorted(content.items()):
            info = ZipInfo(name, date_time=(2026, 12, 26, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(io.BytesIO(out.getvalue())) as z:
        assert z.testzip() is None and sorted(content) == z.namelist()
        for name, data in content.items():
            assert data == z.read(name), name
    return out.getvalue()


def main(mode):
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    build.SRC = build.OUT = SRC
    sources = [source(n) for n in STUDIES]
    papers, manuscripts = [], {}
    for f in sources:
        paper = f.with_suffix(".pdf")
        tarball = package(f.name, f.read_bytes())
        body = unpack(tarball, f)
        if mode == "build":
            build.typeset(f)
        if mode != "verify":
            rebuild(f, body, expected=paper)
            write(DIST / (f.stem + ".tar.gz"), tarball)
        manuscripts[f.stem + ".tar.gz"] = tarball
        papers.append(paper)
        print(f"{f.name}  {paper.stat().st_size:,} bytes", flush=True)
    if mode != "verify":
        BOUND.parent.mkdir(exist_ok=True)
        build.bind(papers, destination=BOUND, title=TITLE,
                   subject=f"{len(papers)} studies of coding agents, their tools and measurement")
    verify_binding(papers, BOUND, TITLE)
    files = [
        ROOT / name for name in (
            "FRONTIER.md", "build.py", "package_sources.py", "verify_volume.py",
            "build_frontier.py", "supplement/verify_frontier.py"
        )
    ]
    archive = release([BOUND, SUPPORT, *files, *sources, *papers, *support()], manuscripts)
    if mode == "verify":
        # Reconstruct and compare each member independently of zlib version.
        with ZipFile(BUNDLE) as original, ZipFile(io.BytesIO(archive)) as expected:
            assert original.testzip() is None
            assert original.namelist() == expected.namelist()
            for member in expected.namelist():
                if member.startswith("manuscripts/"):
                    unpack(original.read(member), SRC / (Path(member).name[:-7] + ".tex"))
                elif member != "SHA256SUMS":
                    assert original.read(member) == expected.read(member), member
            hashes = "".join(f"{sha256(original.read(name)).hexdigest()}  {name}\n"
                             for name in original.namelist() if name != "SHA256SUMS")
            assert hashes.encode() == original.read("SHA256SUMS")
    else:
        write(BUNDLE, archive)
    print(f"{BUNDLE.name}  {BUNDLE.stat().st_size:,} bytes  {sha256(BUNDLE.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("build", "repack", "verify"), nargs="?", default="build",
                   help="build twice, rebuild manuscript packages only, or verify without TeX")
    main(p.parse_args().mode)
