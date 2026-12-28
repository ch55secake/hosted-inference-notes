"""Exercise the offline page against the underlying records in a local browser."""

import argparse
import itertools
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "editions")]
from plan import CASES

import tables as t


def num(s):
    return s.replace(",", "").replace("−", "-").replace("+", "").strip()


def run(page, folder):
    def text(k):
        return page.locator("#" + k).inner_text().strip().lower()

    def choose(k, x):
        page.locator("#" + k).select_option(str(x))

    def tab(k):
        page.locator('nav a[href="#' + k + '"]').click()
        page.locator("#" + k).wait_for(state="visible")
        assert page.locator("section:visible").count() == 1
        assert page.locator("nav [aria-current]").get_attribute("href") == "#" + k

    def layout(k):
        for w in (
            1340,
            1110,
            989,
            971,
            930,
            825,
            801,
            750,
            710,
            650,
            550,
            442,
            390,
            360,
            320,
        ):
            page.set_viewport_size({"width": w, "height": 980})
            bad = page.locator(
                "body,header,nav,main,section:not([hidden]),section:not([hidden]) :is(article,table,.filters,.stat,.sheet,.bar,.ledger,.readout)"
            ).evaluate_all(
                "(els)=>els.filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>[e.tagName,e.id,e.className,e.scrollWidth,e.clientWidth])"
            )
            assert not bad, (k, w, bad)
            if folder and w in (1340, 390):
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(
                    path=str(folder / f"{k}-{w}.png"), full_page=True, caret="initial"
                )
        page.set_viewport_size({"width": 1340, "height": 980})

    def grid(k):
        return {
            v[0]: [num(x) for x in v[1:]]
            for v in page.locator("#" + k + " tbody tr").evaluate_all(
                "(a)=>a.map(x=>[x.dataset.key,...Array.from(x.querySelectorAll('td'),z=>z.textContent)])"
            )
        }

    def stats(k):
        return [num(s) for s in page.locator("#" + k + " .stat b").all_text_contents()]

    d = t.catalog()
    assert "never existed" in text("reason")
    layout("versions")
    records = t.rows("editions")
    assert page.locator("#scenario option").count() == len(CASES)
    reads = 0
    for k, case in CASES.items():
        choose("scenario", k)
        rows = [r for r in records if r["case"] == k]
        assert len(rows) == 3 and all(
            str(q["exit"]) == text("reported")[0] for q in rows
        )
        assert "recorded" in text("source-kind")
        v = case.states()
        last = case.release if case.release is not None else len(v) - 1

        def pick(key, idx):
            return page.locator(f'#states [data-pick="{key}"][data-index="{idx}"]')

        for i in range(last + 1):
            for j in range(i, last + 1):
                pick("a", i).click()
                pick("b", j).click()
                a, b = v[i][0], v[j][1]
                assert text("seen") == f"{a} + {b} = {a + b}"
                assert text("reported") == ("0 · pass" if a + b == 20 else "1 · fail")
                assert text("expected").endswith(
                    "pass" if sum(v[-1][:2]) == 20 else "fail"
                )
                original = (i, j) == (case.first, case.second)
                assert original == ("recorded" in text("source-kind"))
                assert page.locator("#reset").is_disabled() == original
                assert page.locator('#states [aria-pressed="true"]').count() == 2
                reads += 1
        for j in range(last + 1, len(v)):
            assert pick("a", j).is_disabled() and pick("b", j).is_disabled()
        if page.locator("#reset").is_enabled():
            page.locator("#reset").click()
            assert text("reported")[0] == str(rows[0]["exit"])
    choose("scenario", "phantom")
    page.locator('#states [data-pick="a"][data-index="2"]').press("Enter")
    assert text("seen") == "18 + 1 = 19" and "simulated" in text("source-kind")
    page.locator('#states [data-pick="b"][data-index="0"]').press("Space")
    assert text("seen") == "19 + 3 = 22"
    page.locator("#reset").click()
    for key, x in grid("policies").items():
        c = t.edition_score.reduce(records)[key]
        assert list(map(int, x)) == [
            c[k] for k in ("current", "different", "wrong", "false_pass")
        ]
    for key, a in d["exposure"].items():
        choose("field-panel", key)
        assert text("cross").startswith(f"{a['overlap_zero']['n']} of {a['zero']['n']}")
    tab("paired")
    layout("paired")
    trials = t.score_pairs.members()
    visited = 0
    for hold in [124000, 1200]:
        choose("pair-hold", hold)
        records = [q for q in trials if q["hold"] == hold]
        keys = {t.score_pairs.key(r) for r in records}
        assert set(grid("pair-table")) == keys
        for key in sorted(keys):
            choose("pair-mode", key)
            rows = [q for q in records if t.score_pairs.key(q) == key]
            account = grid("pair-table")[key]
            assert list(map(int, account[:4])) == [len(rows)] + [
                sum(r[col] for r in rows) for col in ("shown", "requests", "titles")
            ]
            assert (
                page.locator("#pair-table tr.strong").get_attribute("data-key") == key
            )
            for i, r in enumerate(rows):
                choose("pair-run", i)
                observed = text("pair-output")
                assert ("acknowledgement only" in observed) == (not r["shown"])
                assert " → ".join(map(str, r["coverage"])) in observed
                assert ("running" in observed) == ("running" in r["receipts"])
                if r["shown"]:
                    assert ("pack failed" in observed) == bool(r["slow_exit"])
                    assert ("unit failed" in observed) != bool(r["slow_exit"])
                assert page.locator("#pair-bars .test-track").count() == sum(
                    k is not None for k in r["starts_us"]
                )
                assert (
                    "observed overlap" in text("pair-span")
                    and "no observed" not in text("pair-span")
                ) == ((r["overlap_us"] or 0) > 0)
                visited += 1
    assert visited == len(trials) == 52
    layout("paired")
    tab("verdict")
    layout("verdict")
    actual = t.rows("host")
    for n, timing in (("pending", 0), ("queued", 12)):
        choose("api-order", n)
        assert text("api-results").startswith(str(timing) + " of 12")
        assert "12 of 12" in text("api-results")
        assert ("execution 2" in text("api-flow")) == (n == "pending")
    for a, b, c in itertools.product(
        t.delivery.ARMS, ("any", "0", "1"), ("any", "150", "650", "2000")
    ):
        choose("caller", a)
        choose("truth", b)
        choose("hold", c)
        rows = [
            z
            for z in actual
            if (b == "any" or z["exit"] == int(b))
            and (c == "any" or z["delay"] == int(c))
        ]
        for name, numbers in grid("host-table").items():
            group = [z for z in rows if z["mode"] == name]
            assert list(map(int, numbers)) == [len(group)] + [
                sum(z[k] for z in group)
                for k in ("requests", "titles", "done_at_exit", "shown")
            ]
        assert page.locator("#host-table tr.strong").get_attribute("data-key") == a
        description = text("host-output")
        assert ("no verdict" in description) == (a == "pending")
        assert ("check submitted" in description) == (a != "foreground")
        assert ("before gate release" in text("host-time")) == (a == "pending")
        if b != "any" and a != "pending":
            assert (
                "the test passed." if b == "0" else "the test failed."
            ) in description
    tab("delivery")
    layout("delivery")
    for p, mode, m in itertools.product(
        t.PANELS, ("confirmed", "linked"), (0, 100, 1000, 2000)
    ):
        choose("build-panel", p)
        choose("strength", mode)
        choose("buffer-ms", m)
        f = d["builds"][p]
        y = f[mode + "_cross_zero"]
        assert list(map(int, stats("build-result"))) == [
            f["join_cross_zero"]["n"],
            y["n"],
            y["before_last_" + str(m)],
            y["later_than_last_" + str(m)],
        ]
        q = f[mode + "_async"]
        assert text("build-window").startswith(
            str(q["another_" + str(m)]) + " of " + str(q["n"])
        )
        r = d["reports"][p]["reports"]
        assert text("build-resume").startswith(str(r["resumed"]) + " of " + str(r["n"]))
        for field, suffix in [
            ("message", "message"),
            ("token", "token"),
            ("created", "tool"),
            ("dispatch", ""),
        ]:
            v = y[("last_" + suffix if suffix else "before_last") + "_" + str(m)]
            n = page.locator(
                '#build-result .bar[data-key="' + field + '"] b'
            ).inner_text()
            assert abs(float(n[:-1]) - v * 100 / y["n"]) < 0.006
    tab("checks")
    layout("checks")
    views = 0
    for series in t.TRIALS:
        choose("suite", series)
        axes = (
            ["any", "pass", "wrong"] + (["syntax"] if series == "checks" else []),
            {
                "checks": ["all", "2", "24576"],
                "framework": ["all", "32", "4096"],
                "filtered": ["all"],
            }[series],
            ["any", "all", "diagnostic", "absent"]
            if series == "filtered"
            else ["any", "head", "tail"],
        )
        for program, size, side in itertools.product(*axes):
            choose("case", program)
            if series != "filtered":
                choose("length", size)
            choose("side", side)
            x = grid("check-result")
            ref = t.trial_counts(series, side=side, size=size, case=program)
            assert x.keys() == ref.keys()
            for name, q in ref.items():
                expected = [
                    f"{q[k]} / {q['n']}" for k in ("complete", "exit_ok", "matched")
                ] + [str(q["zero_wrong"])]
                assert x[name][:-1] == expected, (
                    series,
                    program,
                    size,
                    side,
                    name,
                    x[name],
                    expected,
                )
                assert Decimal(x[name][-1]) == (Decimal(q["body"]) / q["n"]).quantize(
                    Decimal("0.1"), rounding=ROUND_HALF_UP
                )
            views += 1
    tab("loops")
    layout("loops")
    for k, mode, weight in itertools.product(t.PANELS, ("strict", "notices"), t.COSTS):
        choose("loop-panel", k)
        choose("mode", mode)
        choose("weight", weight)
        a = d["cycles"][mode][k]
        b = t.screens(d, k, mode)
        n = a["scope"][weight]
        assert stats("loop-result")[:3] == list(
            map(
                str,
                [a["scope"]["n"], a["exact"]["returns"], a["exact"].get("closed", 0)],
            )
        )
        actual = page.locator("#loop-result .bar b").all_text_contents()
        expected = [
            t.pct(rec.get(tag, {}).get(weight, 0), n)
            for tags, rec in ((t.TAGS, a), (t.LOSS, b))
            for tag in tags
            if mode == "notices"
            or tag not in ("minus", "exact_joint", "exact_joint_react")
        ]
        assert actual == expected, (k, mode, weight, actual, expected)
    tab("clocks")
    layout("clocks")
    for sec, a in d["stalls"]["reserved"]["deadlines"]["first"].items():
        choose("threshold", sec)
        v = stats("raw-clock")
        assert v[0] == str(a["hits"]) + " / 40" and v[1] == str(a["wrong"])
        assert float(v[2][:-2]) == a["lead_ms"] / 1000
        assert v[3] == t.pct(
            a["lead_ms"], d["cycles"]["notices"]["reserved"]["scope"]["ms"]
        )
    for wake, pad in itertools.product(["short", "extended"], [-2000, 0, 2000]):
        choose("wake", wake)
        choose("pad", pad)
        assert text("awake").startswith("0 of 33") and "6 of 39" in text("awake")
    tab("review")
    layout("review")
    for panel, setup, lag in itertools.product(
        d["prepare"], [100, 250, 500, 1000], [0, 25, 100, 250]
    ):
        choose("review-panel", panel)
        choose("setup", setup)
        choose("lag", lag)
        x = grid("review-result")
        assert x.keys() == t.LABELS.keys()
        for rule in t.LABELS:
            a = d["prepare"][panel]["policies"][rule]
            assert list(map(int, x[rule][:3])) == [
                a["counts"].get(k, 0) for k in ("issued", "useful", "discarded")
            ]
            assert int(x[rule][-1]) == a["lead"].get(
                f"lag_{lag}_{setup}" if lag else f"benefit_{setup}", 0
            )
            m = a["lead"].get("median_twice")
            assert (x[rule][-2] == "—") if m is None else float(x[rule][-2]) == m / 2
    tab("writing")
    layout("writing")
    for arm, pair in itertools.product(t.ARMS, t.PAIRS):
        choose("arm", arm)
        choose("indices", pair)
        f = d["long-test"][arm]["panels"][pair]
        assert list(map(int, stats("writing-result"))) == [
            f["pairs"],
            -f["before"],
            f["after"],
            f["total"],
        ]
        s = [
            int(num(v))
            for v in page.locator("#writing-result .bar b").all_text_contents()
        ]
        assert sum(s[:5]) == f["after"] == sum(s[5:])
    page.locator(".skip").focus()
    page.keyboard.press("Enter")
    assert page.locator("#writing").is_visible()
    page.go_back()
    page.locator("#review").wait_for(state="visible")
    page.goto((ROOT / "explore.html").as_uri() + "#checks")
    page.locator("#checks").wait_for(state="visible")
    assert len(page.locator("script[src],link,iframe,img,video").all()) == 0
    assert page.locator("body").evaluate(
        "e=>!/NaN|undefined|Infinity/.test(e.textContent.split('\"use strict\"')[0])"
    )
    print(
        f"{reads} read orders, {views} trial filters, 60 window views, 14 clock settings, 64 review settings, 6 attempt pairs, 48 terminal filters, 2 server schedules, 48 build filters, 52 two-test cases and 15 widths on each of 9 pages."
    )


def main():
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("chromium", "webkit"), default="chromium")
    parser.add_argument("--browser")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(exist_ok=True, parents=True)
    errors = []
    with sync_playwright() as pw:
        browser = getattr(pw, args.engine).launch(
            headless=True, executable_path=args.browser
        )
        try:
            ctx = browser.new_context(
                offline=True, viewport={"width": 1340, "height": 980}
            )
            page = ctx.new_page()
            page.set_default_timeout(4000)
            page.on(
                "request",
                lambda r: (
                    None
                    if r.url.startswith("file:")
                    else errors.append("external request")
                ),
            )
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "console",
                lambda m: errors.append(m.text) if m.type == "error" else None,
            )
            page.goto((ROOT / "explore.html").as_uri())
            run(page, args.screenshots)
            assert not errors, errors
            print("Verified", args.engine, browser.version, "offline.")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
