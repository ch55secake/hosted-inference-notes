# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf==2.3", "pillow==13.0.0"]
# ///
"""Inspect the individual papers and check the navigation in the bound edition."""
from collections import Counter
from pathlib import Path
import sys

import pymupdf
from PIL import Image


def render(path):
    pdf = pymupdf.open(path)
    sheet = Image.new("RGB", (2 * 514, (len(pdf) + 1) // 2 * 694), "#ccd3d6")
    fonts = set()
    urls = set()
    print(path.name, len(pdf), "pages")
    for i, page in enumerate(pdf):
        for font in page.get_fonts():
            fonts.add(font[3].split("+")[-1])
            assert font[1] != "n/a", "Unembedded font"
        for entry in page.get_links():
            if entry["kind"] == pymupdf.LINK_URI:
                assert entry["uri"].startswith("https://")
                urls.add(entry["uri"])
            else:
                assert entry["kind"] == pymupdf.LINK_GOTO
                assert 0 <= entry["page"] < len(pdf)
        words = [w for w in page.get_text("words") if w[1] > 45 and w[3] < 644]
        print(f"{i+1:2}  {len(words)} words"
              f"  y {min(w[1] for w in words):.1f}–{max(w[3] for w in words):.1f}",
              "  ", " ".join(w[4] for w in words[:6]), " ... ",
              " ".join(w[4] for w in words[-5:]))
        assert len(words) > 110, (path, i, "short page")
        for w in words:
            assert w[0] >= 44 and w[2] <= 460 and "\ufffd" not in w[4], (path, i, w[:5])
        pix = page.get_pixmap()
        sheet.paste(Image.frombytes("RGB", (pix.width, pix.height), pix.samples),
                    (i % 2 * 514 + 5, i // 2 * 694 + 5))
    print(sorted(fonts), len(urls), "source URLs")
    sheet.save(path.parents[1] / ("proof-" + path.name[:2] + ".png"))


def check_collection(folder, paths):
    def destinations(page, offset):
        return Counter(item["uri"] if item["kind"] == pymupdf.LINK_URI else item["page"] + offset
                       for item in page.get_links())

    book = pymupdf.open(folder / "hosted-inference-notes.pdf")
    assert destinations(book[0], 0) == Counter([1])
    starts = []
    offset = 2
    for path in paths:
        starts.append(offset)
        note = pymupdf.open(path)
        for i, page in enumerate(note):
            bound = book[offset + i]
            assert bound.get_text() == page.get_text(), (path, i)
            assert bound.get_pixmap().samples == page.get_pixmap().samples, (path, i)
            assert destinations(bound, 0) == destinations(page, offset) + Counter([1]), (path, i)
        offset += len(note)
    assert offset == len(book)
    assert [e["page"] for e in book[1].get_links()] == starts
    assert [n - 1 for depth, _, n in book.get_toc() if depth == 1] == [1, *starts]
    sample = Image.new("RGB", (1552, 694), "#e3eae9")
    for i, pg in enumerate((0, starts[1] + 1, starts[-1] + 6)):
        pix = book[pg].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5))
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        img.thumbnail((486, 660), Image.Resampling.LANCZOS)
        sample.paste(img, (17 + i * 516, 17))
    sample.save(folder.parent / "sample.png", optimize=True)
    print(f"{len(book)} pages; contents, outlines, page images and destinations agree")


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "pdf"
    paths = sorted(folder.glob("[0-9][0-9]-*.pdf"))
    for source in paths:
        if len(sys.argv) == 1 or source.name[:2] in sys.argv[1:]:
            render(source)
    if len(sys.argv) == 1:
        check_collection(folder, paths)
