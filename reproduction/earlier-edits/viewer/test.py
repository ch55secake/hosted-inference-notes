"""Exercise the standalone local page with network access disabled."""

import argparse
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--engine", choices=("chromium", "webkit"), default="chromium")
parser.add_argument("--browser", help="Path to an installed browser executable")
parser.add_argument("--screenshots", type=Path)
args = parser.parse_args()
P = args.screenshots
if P:
    P.mkdir(parents=True, exist_ok=True)
R = Path(__file__).resolve().parents[1]
html = R / "explore.html"


def load(name):
    return json.loads((R / "outcomes" / (name + ".json")).read_bytes())


def roundto(v, n):
    return str(Decimal(str(v)).quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP))


def percent(ppm):
    return roundto(ppm / 10000, 2) + "%"


assert html.is_file() and __debug__
with sync_playwright() as p:
    app = getattr(p, args.engine)
    browser = app.launch(headless=True, executable_path=args.browser)
    try:
        ctx = browser.new_context(
            offline=True, viewport={"width": 1300, "height": 1060}
        )
        page = ctx.new_page()
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "request",
            lambda r: None if r.url.startswith("file:") else errors.append("network"),
        )
        page.goto(html.as_uri())

        def val(k):
            return page.locator("#" + k).inner_text()

        def select(k, v):
            page.locator("#" + k).select_option(str(v))

        def slide(k, v):
            page.locator("#" + k).evaluate(
                "(e,n)=>{e.value=n;e.dispatchEvent(new Event('input'));}", v
            )

        def tab(k):
            page.locator('nav a[href="#' + k + '"]').click()
            page.locator("section#" + k).wait_for(state="visible")
            assert page.locator("nav a[aria-current]").get_attribute("href") == "#" + k

        def layout(k):
            for w in (1300, 1024, 920, 831, 746, 710, 620, 520, 390, 360, 320):
                page.set_viewport_size({"width": w, "height": 1060})
                sc = page.locator(
                    "body,header,nav,main,section:not([hidden]),section:not([hidden]) article,section:not([hidden]) .stat"
                ).evaluate_all("(a)=>a.map(e=>[e.tagName,e.scrollWidth,e.clientWidth])")
                assert all(x <= y + 2 for _, x, y in sc), (args.engine, k, w, sc)
                if P and w in (1300, 390):
                    page.evaluate("window.scrollTo(0,0)")
                    page.screenshot(
                        path=str(P / (k + "-" + str(w) + ".png")), full_page=True
                    )
            page.set_viewport_size({"width": 1300, "height": 1060})

        def metrics(k):
            return [
                s.replace(",", "")
                for s in page.locator("#" + k + " .metric").all_text_contents()
            ]

        assert page.locator("#phase").is_visible(), errors
        layout("phase")
        groups = json.loads((R / "phase/extra.json").read_bytes())
        for sample, t in groups.items():
            select("phase-set", sample)
            for label in ("scan", "phase", "text"):
                select("phase-rule", label)
                c = t[label]
                assert metrics("phase-stats")[:3] == [
                    str(c[g]) for g in ("hit", "miss", "false")
                ]
        for case, x in json.loads((R / "phase/results.json").read_bytes())[
            "cases"
        ].items():
            select("phase-trial", case)
            assert page.locator("#phase-track li").count() == 4
            assert ("Withdraw" in val("phase-track")) == bool(x["retracted"])
            assert ("Median lead" in val("phase-clock")) == bool(x["preview"])
        tab("preview")
        layout("preview")
        for arm, t in json.loads((R / "preview/test.json").read_bytes()).items():
            select("patch-arm", arm)
            for rule in ("first", "two", "all", "merged", "whole", "repeat"):
                select("patch-rule", rule)
                assert metrics("patch-stats") == [
                    str(t[rule].get(g, 0))
                    for g in ("known_jobs", "hit", "lead", "pass_lead")
                ]
        for k, v in json.loads((R / "preview/host.json").read_bytes())["reserved"][
            "strict"
        ].items():
            if k == "scope":
                continue
            select("offer", k)
            assert val("offer-detail").startswith(
                str(v["prior_ten"]) + " of " + str(v["notices"]) + " notices"
            )
        tab("checks")
        assert "2.57%" in val("timing"), errors
        layout("checks")
        page.locator(".delta").nth(3).click()
        assert (
            page.locator("#block").input_value() == "3"
            and page.locator(".delta").nth(3).get_attribute("aria-pressed") == "true"
        )
        cells = 0
        for run, path in enumerate(("timing", "repeat_timing")):
            select("series", run)
            for key, r in load(path)["cells"].items():
                lib, rest = key.split("_", 1)
                select("lib", lib)
                select("scene", rest)
                for control, method in [("post", "vs_post"), ("final", "gain")]:
                    select("baseline", control)
                    q = r[method]
                    numbers = page.locator("#timing .metric").all_text_contents()
                    assert numbers == [
                        percent(q["interval_us"]["ppm"]),
                        roundto(q["interval_us"]["median"] / 1000, 3) + " ms",
                        f"{q['interval_us']['positive']} / {r['n']}",
                        percent(q["process_us"]["ppm"]),
                    ], (key, control, numbers)
                    assert page.locator(".delta").count() == r["n"]
                    assert page.locator('.trace[role="img"]').count() == 2
                    cells += 1
        tab("work")
        assert "1.00%" in val("mass") and "26,722" in val("net")
        assert "220 ms twice" in val("double")
        layout("work")
        slide("lookups", 900)
        slide("patch", 0)
        assert "600 ms twice" in val("double")
        for split in ("dev", "later", "other", "new", "reserved"):
            select("cohort", split)
            for key in [
                "native",
                "inspect_text",
                "syntax",
                "spaced",
                "tracked",
                "any_shell",
                "unresolved",
            ]:
                select("policy", key)
                assert "NaN" not in val("work") and "undefined" not in val("work")
        tab("evidence")
        assert "61" in val("alarms") and "60 extra calls" in val("alarm-gain")
        layout("evidence")
        for model in ["opus", "sol", "pooled"]:
            select("model", model)
            for policy, x in load("comparison")["assessment"][model]["alarms"].items():
                select("gate", policy)
                assert list(
                    map(int, page.locator("#alarms .metric").all_text_contents())
                ) == [x.get(k, 0) for k in ("alarm", "hit", "useful", "gain")]
        select("gate", "oracle")
        assert "83" in val("alarms")
        tab("order")
        assert "0.48%" in val("contrasts") and "5.00 calls" in val("bias")
        layout("order")
        slide("short", 21)
        assert "Equal lengths" in val("bias")
        for model in ["opus", "sol", "sonnet_56", "opus_56", "astra_63"]:
            select("author", model)
            for tag in (
                ["primary", "left", "right", "all"]
                if model in ("opus", "sol")
                else ["first", "second", "all"]
            ):
                select("pair", tag)
                series = (
                    (
                        load("order")[model]
                        if tag == "all"
                        else load("paired")["test"][model]
                    )
                    if model in ("opus", "sol")
                    else load("transfer_pairs")[model]
                )
                change = series[tag]["change_ppm"]
                assert page.locator("#contrasts .metric").all_text_contents()[1:] == [
                    percent(change[k]) for k in ("calls", "out", "ms")
                ]
        tab("reuse")
        layout("reuse")
        assert page.locator("#matrix button").count() == 36
        new = load("../reuse/outcomes/results")["client"]["cells"]
        assert len(new) == 16
        extra = 0
        for form in ("global", "module"):
            select("form", form)
            for lib in ("default", "minimal"):
                select("libs", lib)
                for version in ("7.0.2", "7.1.2"):
                    select("version", version)
                    n = 12 if version == "7.0.2" and form == "global" else 0
                    assert page.locator("#matrix .no").count() == n
                    for idx, detail in [
                        (16, "hid a new error"),
                        (2, "survived a fix"),
                        (4, "old error message"),
                    ]:
                        page.locator("#matrix button").nth(idx).click()
                        assert (detail if n else "diagnostic bytes agree") in val(
                            "transition"
                        )
                for condition in (
                    "direct_500",
                    "direct_100",
                    "direct_0",
                    "reverse_500",
                ):
                    select("condition", condition)
                    cell = new[form + "_" + lib + "_" + condition]
                    for policy in (
                        "early_ready",
                        "early_fresh",
                        "reuse_final",
                        "reuse_early",
                        "joint",
                        "early_vs_reuse",
                    ):
                        select("treatment", policy)
                        x = cell[policy]["interval_us"]
                        p1 = cell[policy]["process_us"]
                        stats = page.locator("#reuse-stats .metric").all_text_contents()
                        assert stats == [
                            percent(x["ppm"]),
                            roundto(x["median"] / 1000, 3) + " ms",
                            f"{x['wins']} / {x['pairs']}",
                            percent(p1["ppm"]),
                        ], (form, lib, policy, stats)
                        extra += 1
        tab("order")
        page.evaluate("location.hash='evidence'")
        page.locator("#evidence").wait_for(state="visible")
        page.go_back()
        page.locator("#order").wait_for(state="visible")
        assert not errors, errors
        print(
            args.engine,
            cells + extra,
            "timing cells, 77 layouts, all alarm rules, compiler grids and pair contrasts passed offline",
        )
    finally:
        browser.close()
