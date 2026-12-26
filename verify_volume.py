# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf==1.26.5"]
# ///
"""Offline checks for the standalone papers, bookmarks, internal links and bound volume."""
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import pymupdf as pdf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "pdf"
ARCHIVE = ROOT / "dist" / "boxing-day-2026.zip"
COMBINED = OUT / "hosted-inference-notes.pdf"


def destination(doc, item):
    page = item["page"]
    assert 0 <= page < len(doc)
    x, y = item["to"]
    if item["kind"] == pdf.LINK_NAMED:
        assert doc.resolve_names()[item["nameddest"]]["page"] == page
        y = doc[page].rect.height - y
    assert (x, y) in doc[page].rect
    return page, x, y


def compare(a, b, source, book, offset):
    assert b["kind"] == pdf.LINK_GOTO
    p, x, y = destination(source, a)
    q, u, v = destination(book, b)
    assert p + offset == q and abs(x - u) < .01 and abs(y - v) < .01, (a, b)


def verify():
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    papers = sorted(OUT.glob("[0-9][0-9]-*.pdf"))
    sources = sorted((ROOT / "src").glob("[0-9][0-9]-*.tex"))
    assert papers and [p.stem for p in papers] == [p.stem for p in sources]
    assert all(p.name[:2] == f"{n:02d}" for n, p in enumerate(papers, 1))
    index = (ROOT / "README.md").read_text()
    for path in papers + [COMBINED]:
        assert f"](pdf/{path.name})" in index, path
    if ARCHIVE.exists():
        with ZipFile(ARCHIVE) as z:
            assert z.testzip() is None
            assert z.namelist() == [p.name for p in papers + [COMBINED]]
            for p in papers + [COMBINED]:
                assert p.read_bytes() == z.read(p.name), p
        print("ZIP verified")
    else:
        print("No local ZIP. Run the complete build to check the archive too.")

    verify_binding(papers, COMBINED)


def verify_binding(papers, combined, title=None):
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    external = internal = cursor = offset = 0
    with pdf.open(combined) as book:
        if title:
            assert book.metadata["title"] == title
        assert not book.metadata["author"]
        toc = book.get_toc(simple=False)
        for path in papers:
            n = int(path.name[:2])
            with pdf.open(path) as src:
                title = src.metadata["title"]
                assert title and not src.metadata["author"]
                assert src.metadata["creationDate"] == "D:20261226000000Z"
                assert toc[cursor][:3] == [1, f"{n:02d}  {title}", offset + 1]
                cursor += 1
                for level, heading, number, link in src.get_toc(simple=False):
                    assert toc[cursor][:3] == [level + 1, heading, number + offset]
                    compare(link, toc[cursor][3], src, book, offset)
                    cursor += 1
                fonts = set()
                for i, a in enumerate(src):
                    b = book[offset + i]
                    assert a.rect == b.rect == pdf.Rect(0, 0, 612, 792)
                    assert a.get_text() == b.get_text() and a.get_text().strip()
                    assert a.get_pixmap().digest == b.get_pixmap().digest, (path, i)
                    for xref, *_ in a.get_fonts():
                        if xref not in fonts:
                            assert src.extract_font(xref)[3], (path, i, xref)
                            assert src.xref_get_key(xref, "ToUnicode")[0] == "xref"
                            fonts.add(xref)
                    for x, y in zip(a.get_links(), b.get_links(), strict=True):
                        assert all(abs(u - v) < .01 for u, v in zip(x["from"], y["from"]))
                        if x["kind"] == pdf.LINK_URI:
                            assert x["uri"] == y["uri"]
                            url = urlsplit(x["uri"])
                            assert url.scheme in ("http", "https") and url.netloc
                            assert not re.search(r"\s|\\", x["uri"]), (path, x["uri"])
                            external += 1
                        else:
                            compare(x, y, src, book, offset)
                            internal += 1
                offset += len(src)
        assert cursor == len(toc) and offset == len(book)
    print(f"{len(papers)} papers, {offset} pages, {cursor} bookmarks, "
          f"{external} web links and {internal} internal links verified")


if __name__ == "__main__":
    verify()
