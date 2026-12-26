# /// script
# requires-python = ">=3.9"
# dependencies = ["pymupdf==1.26.5"]
# ///
"""Build the LaTeX papers, bind the PDF collection, and pack the ZIP."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pymupdf

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
OUT = ROOT / "pdf"
ZIP_PATH = ROOT / "dist" / "boxing-day-2026.zip"
EPOCH = "1798243200"


def typeset(source):
    with tempfile.TemporaryDirectory(prefix="hosted-inference-") as tmp:
        outdir = Path(tmp)
        env = dict(os.environ, SOURCE_DATE_EPOCH=EPOCH, FORCE_SOURCE_DATE="1")
        # By default pdfTeX includes the random output path in the trailer ID.
        # Each manuscript is self-contained, so its digest is a stable seed.
        seed = sha256(source.read_bytes()).hexdigest()
        command = [
            "latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error",
            rf"-usepretex=\pdftrailerid{{{seed}}}",
            "-file-line-error", f"-outdir={outdir}", source.name,
        ]
        try:
            result = subprocess.run(command, cwd=SRC, env=env, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except FileNotFoundError:
            raise SystemExit("latexmk not found; install TeX Live with latexmk and pdfLaTeX")
        if result.returncode:
            log = outdir / (source.stem + ".log")
            detail = log.read_text(errors="replace") if log.exists() else result.stdout
            raise SystemExit(f"latexmk failed for {source.name}:\n{detail[-4000:]}")
        built = outdir / (source.stem + ".pdf")
        if not built.exists():
            raise SystemExit(f"latexmk produced no PDF for {source.name}:\n{result.stdout[-4000:]}")
        OUT.mkdir(exist_ok=True)
        destination = OUT / built.name
        destination.write_bytes(built.read_bytes())
    return destination


def to_page(doc, page_number, point):
    """Convert PDF (bottom-left) destination coordinates to page (top-left) coordinates."""
    return pymupdf.Point(point) * ~doc[page_number].transformation_matrix


def goto(point, zoom=0.0):
    return {"kind": pymupdf.LINK_GOTO, "to": pymupdf.Point(point), "zoom": zoom}


def link_specs(doc, name):
    names = None
    pages = []
    for page in doc:
        specs = []
        for link in page.get_links():
            kind = link["kind"]
            if kind == pymupdf.LINK_URI:
                specs.append({"kind": kind, "from": link["from"], "uri": link["uri"]})
                continue
            if kind not in (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED):
                raise SystemExit(f"{name}: unsupported link type {kind}")
            target = link.get("page", -1)
            to = link.get("to")
            if kind == pymupdf.LINK_NAMED:
                if target < 0 or to is None:
                    if names is None:
                        names = doc.resolve_names()
                    dest = names.get(link.get("nameddest"))
                    if dest is None:
                        raise SystemExit(f"{name}: unresolved link destination: {link!r}")
                    target, to = dest["page"], dest.get("to")
            if not 0 <= target < len(doc):
                raise SystemExit(f"{name}: link target outside document: {link!r}")
            if kind == pymupdf.LINK_NAMED and to is not None:
                to = to_page(doc, target, to)
            specs.append({
                "kind": pymupdf.LINK_GOTO, "from": link["from"], "page": target,
                "to": pymupdf.Point(to) if to is not None else pymupdf.Point(0, 0),
                "zoom": link.get("zoom", 0.0),
            })
        pages.append(specs)
    return pages


def bookmark_specs(doc):
    entries = []
    for level, title, page, dest in doc.get_toc(simple=False):
        if not 1 <= page <= len(doc):
            raise SystemExit(f"bad bookmark page: {title!r}")
        point = dest.get("to")
        if dest.get("kind") == pymupdf.LINK_NAMED and point is not None:
            point = to_page(doc, page - 1, point)
        entries.append((level, title, page,
                        goto(point if point is not None else (0, 0), dest.get("zoom", 0.0))))
    return entries


def bind(paths, *, title="Hosted Inference Notes · Boxing Day edition",
         subject=None, destination=None):
    book = pymupdf.open()
    toc = []
    offset = 0
    for path in paths:
        src = pymupdf.open(path)
        try:
            paper_title = (src.metadata or {}).get("title", "").strip()
            if not paper_title:
                raise SystemExit(f"{path.name}: missing PDF title metadata")
            links = link_specs(src, path.name)
            marks = bookmark_specs(src)
            toc.append([1, f"{path.name[:2]}  {paper_title}", offset + 1, goto((72, 36))])
            for level, heading, page, target in marks:
                toc.append([level + 1, heading, offset + page, target])
            book.insert_pdf(src, links=False)
        finally:
            src.close()
        for i, specs in enumerate(links):
            for spec in specs:
                link = dict(spec)
                if link["kind"] == pymupdf.LINK_GOTO:
                    link["page"] += offset
                book[offset + i].insert_link(link)
        offset += len(links)
    if offset != len(book):
        raise SystemExit("combined page count mismatch")
    book.set_toc(toc, collapse=1)
    book.set_metadata({
        "title": title,
        "subject": subject or f"{len(paths)} working papers on the economics of reasoning with code",
        "creationDate": "D:20261226000000Z",
        "modDate": "D:20261226000000Z",
    })
    destination = destination or OUT / "hosted-inference-notes.pdf"
    book.save(destination, garbage=4, deflate=True, no_new_id=True)
    pages = len(book)
    book.close()
    return destination, pages


def pack(paths, combined):
    ZIP_PATH.parent.mkdir(exist_ok=True)
    with ZipFile(ZIP_PATH, "w") as archive:
        for path in [*paths, combined]:
            info = ZipInfo(path.name, date_time=(2026, 12, 26, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    return ZIP_PATH


def main(selection):
    sources = sorted(SRC.glob("[0-9][0-9]-*.tex"))
    numbers = [source.name[:2] for source in sources]
    if selection:
        unknown = sorted(set(selection) - set(numbers))
        if unknown:
            raise SystemExit("Unknown paper number: " + ", ".join(unknown))
        wanted = set(selection)
        sources = [source for source in sources if source.name[:2] in wanted]
    elif not numbers or numbers != [f"{i:02d}" for i in range(1, len(sources) + 1)]:
        raise SystemExit("Expected consecutive sources starting at 01. Found "
                         + (", ".join(numbers) or "none"))
    OUT.mkdir(exist_ok=True)
    paths = []
    for source in sources:
        path = typeset(source)
        paths.append(path)
        print(f"pdf/{path.name}  ({path.stat().st_size:,} bytes)")
    if selection:
        return
    combined, pages = bind(paths)
    print(f"pdf/{combined.name}  ({pages} pages)")
    pack(paths, combined)
    print("dist/boxing-day-2026.zip")


if __name__ == "__main__":
    main(sys.argv[1:])
