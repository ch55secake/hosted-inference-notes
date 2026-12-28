"""Exercise the offline viewer in a browser on the selected HTML file."""

from playwright.sync_api import sync_playwright
from pathlib import Path
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--engine", choices=("chromium", "webkit"), default="chromium")
parser.add_argument("--browser", help="Path of a compatible, installed browser executable")
parser.add_argument("--screenshots", type=Path, help="Optional directory for screenshots")
args = parser.parse_args()
W = args.screenshots
if W:
    W.mkdir(parents=True, exist_ok=True)
html = Path(__file__).resolve().parents[1] / "explore.html"
assert html.is_file() and __debug__
with sync_playwright() as p:
    app = getattr(p, args.engine)
    browser = app.launch(headless=True, executable_path=args.browser)
    try:
        ctx = browser.new_context(offline=True, viewport={"width": 1300, "height": 1000})
        page = ctx.new_page()
        page.set_default_timeout(5000)
        logs = []
        page.on("pageerror", lambda err: logs.append(str(err)))
        page.on(
            "request",
            lambda r: None if r.url.startswith("file:") else logs.append("network " + r.url[:50]),
        )
        page.goto(html.as_uri())

        def val(k):
            return page.locator("#" + k).inner_text()

        def select(k, v):
            page.locator("#" + k).select_option(str(v))

        def tab(k):
            page.locator('nav a[href="#' + k + '"]').click()
            page.locator("section#" + k).wait_for(state="visible")
            assert page.locator("nav a[aria-current]").get_attribute("href") == "#" + k

        def bounds(k, w):
            page.set_viewport_size({"width": w, "height": 1000})
            for tag in ["body", "main", "section:not([hidden])", ".panel:visible"]:
                sc = page.locator(tag).evaluate_all("(a)=>a.map(e=>[e.scrollWidth,e.clientWidth])")
                assert all(u <= v + 2 for u, v in sc), (app.name, k, w, tag, sc)
            if W and w in (1300, 390):
                page.screenshot(
                    path=str(W / ("explorer-" + k + "-" + str(w) + ".png")), full_page=w == 390
                )

        assert "22 / 24" in val("repair-numbers"), logs
        assert page.locator("#matrix button").count() == 24 and "P02" in val("case-detail")
        widths = (1300, 1024, 920, 831, 710, 620, 500, 390, 360, 320)
        for w in widths:
            bounds("early", w)
        page.locator("#matrix button").first.click()
        assert "Missed a wider check" in val("case-detail")
        select("grade", "passed")
        assert "23 / 24" in val("repair-numbers") and "Passed with extra packet" in val(
            "case-detail"
        )
        select("language", "Python")
        select("opportunity", "short")
        assert "No issues" in val("case-detail")
        select("opportunity", "long")
        assert "5 / 6" in val("repair-numbers")
        select("language", "all")
        assert "6 / 22" in val("repair-numbers")
        select("grade", "strict")
        select("opportunity", "all")
        for i in range(24):
            b = page.locator("#matrix button").nth(i)
            b.focus()
            page.keyboard.press("Enter")
            assert b.text_content() in val("case-detail")
        assert "21 / 23" in val("opening-numbers") and "5 / 24" in val("opening-numbers")
        for cap in (2048, 4096, 8192, 16384, 32768):
            select("opening-cap", cap)
            for method in ("all", "branch", "issue", "primary"):
                select("opening-rule", method)
                assert "/ 23" in val("opening-numbers")
        tab("reads")
        for w in widths:
            bounds("reads", w)
        for n in (2, 4, 8):
            select("width", n)
            for length in (0, 96):
                select("padding", length)
                for vs in ("serial", "parallel"):
                    select("baseline", vs)
                    wording = (
                        "More bytes"
                        if vs == "parallel" and length == 0 and n < 8
                        else "Fewer bytes"
                    )
                    assert wording in val("wire-numbers")
        for n in [2048, 4096, 8192]:
            select("cap", n)
            for target in ["stock", "any", "chosen"]:
                select("target", target)
                if target == "chosen":
                    assert page.locator("#anchor").is_disabled()
                    continue
                for how in ("both", "one"):
                    select("anchor", how)
                    assert page.locator("#exposure tbody tr").count() == 9
        assert "23 / 23" in val("exposure")
        for group in ("dev", "later", "other", "reserved"):
            select("group", group)
            for f in ("native_text", "inspect", "tracked", "native"):
                select("scope", f)
                assert "%" in val("field")
        assert "382 of 10,468" in val("field")
        for limit in (
            "limit2",
            "limit3",
            "limit4",
            "limit8",
            "after_first",
            "cap131072",
            "cap32768",
            "cap8192",
        ):
            select("limit", limit)
            assert "382." in val("bound")
        assert "8 of 10,468 decisions (0.08%)" in val("bound")
        for m in range(2, 9):
            select("fan", m)
            edge = max(0, (1791 - 336 * m) // 2 + 1)
            page.fill("#extra-bytes", str(edge))
            assert "Conditional saves" in val("boundary")
            if edge:
                page.fill("#extra-bytes", str(edge - 1))
                assert "Parallel saves 1 byte." in val("boundary")
            select("availability", "both")
            assert "Conditional saves" in val("boundary")
            select("availability", "one")
        page.fill("#extra-bytes", "-1")
        assert "whole number" in val("boundary")
        tab("placement")
        for w in widths:
            bounds("placement", w)
        for i, rule in enumerate(["bare", "three", "grow", "marker"]):
            select("patch", rule)
            assert ("Compilation" in val("patch-detail")) == (i < 2)
            assert page.locator(".site.wrong").count() == [2, 1, 0, 0][i]
            for s in ("distinct", "assigned", "trial", "large"):
                select("sample", s)
                for pt in ("earliest", "complete") if s in ("distinct", "assigned") else ("none",):
                    if pt != "none":
                        select("point", pt)
                    assert page.locator("#placement-table tbody tr").count() == 4
        assert "328 / 329" in val("placement-table"), val("placement-table")
        page.go_back()
        page.locator("#reads").wait_for(state="visible")
        assert len(logs) == 0, logs
        print(app.name, "passed", len(widths), "widths, all cases and controls")
    finally:
        browser.close()
