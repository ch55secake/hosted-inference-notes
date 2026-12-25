# /// script
# requires-python = ">=3.11"
# dependencies = ["typst==0.15.2", "font-source-sans-pro==0.0.1", "pymupdf==2.3"]
# ///
"""Build all notes, or select by number: uv run build.py 01 03"""
from html import escape
from importlib.metadata import distribution
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pymupdf as pdf
import typst

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
OUT = ROOT / "pdf"
FONTS = distribution("font-source-sans-pro").locate_file("font_source_sans_pro/files")


def typeset(src, **inputs):
    try:
        content, warnings = typst.compile_with_warnings(
            str(src), root=str(ROOT), font_paths=[str(FONTS)],
            ignore_system_fonts=True, timestamp=1798243200, sys_inputs=inputs,
        )
    except typst.TypstError as err:
        raise SystemExit(err.diagnostic) from err
    if warnings:
        raise SystemExit("\n".join(w.diagnostic for w in warnings))
    return content


def jump(page, box, target):
    page.insert_link({"kind": pdf.LINK_GOTO, "from": pdf.Rect(*box),
                      "page": target, "to": pdf.Point(0, 0)})


def reading_room(paths, papers, total):
    def read(name):
        return json.loads((ROOT / "supplement" / name).read_text())

    evidence = read("answers-next/evidence.json")["flash"]
    frontier = read("witness/frontier.json")
    detail = read("witness/summary.json")
    windows = {
        k: dict(coverage=r["coverage"], disjoint=detail[f"mixed-{k}-0"]["pair"],
                copies=detail[f"mixed-{k}-50"]["co_located"])
        for k, r in frontier.items()
    }
    retries = evidence["after_empty"]
    payload = dict(base=evidence["O"], extra=evidence["G"], windows=windows,
                   add=retries["O>G"], remove=retries["G>O"])
    links = []
    for i, (p, path) in enumerate(zip(papers, paths)):
        next_page = papers[i + 1]["start"] if i + 1 < len(papers) else total + 1
        links.append(f'<a class="entry" href="pdf/{path.name}"><span class="number">{p["number"]}</span>'
                     f'<strong>{escape(p["title"])}</strong><small>{next_page - p["start"]} pp. ↗</small></a>')
    template = (SRC / "reading-room.html").read_text()
    page = template.replace("__PAYLOAD__", json.dumps(payload)).replace("__ENTRIES__", "\n".join(links))
    (ROOT / "reading-room.html").write_text(page.replace("__PAGES__", str(total)))


def reading_pack(paths):
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with ZipFile(dist / "boxing-day-2026.zip", "w") as archive:
        for path in [ROOT / "reading-room.html", *paths]:
            info = ZipInfo("Hosted Inference Notes/" + path.relative_to(ROOT).as_posix(),
                           date_time=(2026, 12, 26, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    print("dist/boxing-day-2026.zip")


def collect(paths):
    papers = []
    notes = []
    offset = 2
    for path in paths:
        doc = pdf.open(path)
        notes.append(doc)
        papers.append(dict(number=path.name[:2], title=doc.metadata["title"], start=offset + 1))
        offset += len(doc)
    assert [p["number"] for p in papers] == [f"{i:02}" for i in range(1, 8)]
    front = typeset(SRC / "front.typ", papers=json.dumps(papers))
    book = pdf.open(stream=front, filetype="pdf")
    assert len(book) == 2
    outline = [[1, "Contents", 2]]
    for entry, note in zip(papers, notes):
        offset = len(book)
        outline.append([1, entry["number"] + "  " + entry["title"], offset + 1])
        outline.extend([level + 1, title, num + offset] for level, title, num in note.get_toc())
        book.insert_pdf(note)
    jump(book[0], (340, 600, 465, 649), 1)
    for i, entry in enumerate(papers):
        y = 152 + i * 57
        jump(book[1], (45, y, 460, y + 57), entry["start"] - 1)
    for i in range(2, len(book)):
        jump(book[i], (45, 18, 200, 45), 1)
    book.set_toc(outline, collapse=1)
    book.set_metadata({"title": "Hosted Inference Notes · Boxing Day edition",
                       "subject": "Seven working papers on the economics of reasoning with code",
                       "creationDate": "D:20261226000000Z", "modDate": "D:20261226000000Z"})
    destination = OUT / "hosted-inference-notes.pdf"
    # Preserve Typst's deterministic document ID instead of generating a new trailer ID.
    book.save(destination, garbage=4, deflate=True, reproducible=True, no_new_id=True)
    print(f"pdf/{destination.name}  ({len(book)} pages)")
    reading_room(paths, papers, len(book))
    reading_pack([destination, *paths])


def main(selection):
    sources = sorted(SRC.glob("[0-9][0-9]-*.typ"))
    if selection:
        missing = set(selection) - {s.name[:2] for s in sources}
        if missing:
            raise SystemExit("Unknown paper number: " + ", ".join(sorted(missing)))
        sources = [s for s in sources if s.name[:2] in selection]
    OUT.mkdir(exist_ok=True)
    paths = []
    for src in sources:
        path = OUT / (src.stem + ".pdf")
        content = typeset(src)
        path.write_bytes(content)
        paths.append(path)
        print(f"pdf/{path.name}  ({len(content):,} bytes)")
    if not selection:
        collect(paths)


if __name__ == "__main__":
    main(sys.argv[1:])
