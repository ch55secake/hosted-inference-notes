"""Make a separate one-manuscript source package for each paper.

With --verify-pdfs, compare a fresh build from each package, in isolation,
with the published file. Requires the same TeX toolchain as build.py.
Neither mode uses a network service or submits a manuscript.
"""

import argparse
import gzip
import io
import os
import re
import subprocess
import tarfile
import tempfile
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
OUT = DIST / "manuscripts"
EPOCH = 1798243200
DATE = (2026, 12, 26, 0, 0, 0)


def package(name, body):
    data = io.BytesIO()
    with (
        gzip.GzipFile(filename="", fileobj=data, mode="wb", mtime=0) as stream,
        tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive,
    ):
        entry = tarfile.TarInfo(name)
        entry.size = len(body)
        entry.mtime = EPOCH
        entry.mode = 0o644
        archive.addfile(entry, io.BytesIO(body))
    return data.getvalue()


def unpack(blob, source):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as archive:
        items = archive.getmembers()
        if len(items) != 1 or not items[0].isreg() or items[0].name != source.name:
            raise ValueError(f"Unexpected contents for {source.name}")
        content = archive.extractfile(items[0]).read()
    if content != source.read_bytes():
        raise ValueError(f"Source mismatch for {source.name}")
    return content


def rebuild(source, content, *, expected=None):
    with tempfile.TemporaryDirectory(prefix="paper-standalone-") as path:
        folder = Path(path)
        (folder / source.name).write_bytes(content)
        seed = sha256(content).hexdigest()
        # Match build.py's timestamp and deterministic trailer identifier.
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH), FORCE_SOURCE_DATE="1")
        result = subprocess.run(
            [
                "latexmk",
                "-norc",
                "-pdf",
                "-interaction=nonstopmode",
                "-halt-on-error",
                rf"-usepretex=\pdftrailerid{{{seed}}}",
                "-file-line-error",
                source.name,
            ],
            cwd=folder,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(
                f"Compilation failed for {source.name}\n{result.stdout[-1600:]}\n{result.stderr[-400:]}"
            )
        log = (folder / (source.stem + ".log")).read_text(errors="replace")
        problems = [
            line
            for line in log.splitlines()
            if any(
                s in line
                for s in (
                    "Overfull ",
                    "undefined references",
                    "undefined citations",
                    "multiply defined",
                    "LaTeX Warning:",
                    "Package hyperref Warning:",
                )
            )
        ]
        if problems:
            raise ValueError(
                f"Unresolved warnings in {source.name}\n" + "\n".join(problems)
            )
        pdf = source.stem + ".pdf"
        expected = expected or ROOT / "pdf" / pdf
        if (folder / pdf).read_bytes() != expected.read_bytes():
            raise ValueError(f"Isolated build differs from {expected}")


def main(check):
    sources = sorted((ROOT / "src").glob("[0-9][0-9]-*.tex"))
    if not sources or any(
        not re.fullmatch(rf"{i:02d}-[a-z0-9-]+\.tex", s.name)
        for i, s in enumerate(sources, 1)
    ):
        raise ValueError("Expected consecutively numbered manuscripts")
    contents = {}
    for source in sources:
        blob = package(source.name, source.read_bytes())
        original = unpack(blob, source)
        if check:
            rebuild(source, original)
        contents[source.stem + ".tar.gz"] = blob
        print("Verified", source.name, "and PDF" if check else "", flush=True)
    sums = "".join(
        f"{sha256(blob).hexdigest()}  {name}\n" for name, blob in contents.items()
    )
    contents["SHA256SUMS"] = sums.encode("ascii")
    OUT.mkdir(parents=True, exist_ok=True)
    path = DIST / "manuscripts.zip"
    with ZipFile(path, "w", compression=ZIP_STORED) as archive:
        for name, blob in contents.items():
            (OUT / name).write_bytes(blob)
            entry = ZipInfo(name, date_time=DATE)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, blob)
    with ZipFile(path) as archive:
        if archive.namelist() != list(contents) or archive.testzip() is not None:
            raise ValueError("Invalid manuscript collection")
        for name, expected in contents.items():
            if expected != archive.read(name) or expected != (OUT / name).read_bytes():
                raise ValueError(f"Mismatched archive member {name}")
    print(
        len(sources),
        "manuscripts in dist/manuscripts.zip",
        sha256(path.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-pdfs", action="store_true")
    main(parser.parse_args().verify_pdfs)
