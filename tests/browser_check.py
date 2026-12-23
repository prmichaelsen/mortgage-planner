"""Browser checks for index.html. Run: /mnt/ext/reflection/.venv/bin/python tests/browser_check.py [--shots DIR]
Checks: defaults and payments, live updates, every form control >= 16px computed font size, no overflow at
four viewports in light and dark, no emoji in the page. Optionally saves screenshots."""
import re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()
VIEWPORTS = {"phone": (390, 844), "desktop": (1440, 900), "ultrawide": (3440, 1440), "portrait": (1080, 1920)}
shots = pathlib.Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
if shots: shots.mkdir(parents=True, exist_ok=True)
fails = []
def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok: fails.append(msg)

EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B06\u2705\u274C]")
html = (ROOT / "index.html").read_text()
check(not EMOJI.search(re.sub(r"<script.*?</script>", "", html, flags=re.S)), "no emoji or symbol characters in the markup")
check("Reflect" not in html, "'reflect' never capitalised")

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for scheme in ("light", "dark"):
        for name, (w, h) in VIEWPORTS.items():
            ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, device_scale_factor=1)
            pg = ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(URL); pg.wait_for_selector("#cmp b")
            tag = f"{name}/{scheme}"
            check(not errs, f"{tag}: no page errors {errs}")
            if name == "phone" and scheme == "light":
                txt = pg.inner_text("#cmp")
                check("$2,505.15" in txt and "$2,344.54" in txt, "defaults show $2,505.15 and $2,344.54 monthly P&I")
                # controls >= 16px
                bad = pg.evaluate("""() => [...document.querySelectorAll('input, select, textarea, button')]
                    .map(e => [e.id || e.className || e.tagName, parseFloat(getComputedStyle(e).fontSize)]).filter(x => x[1] < 16)""")
                check(not bad, f"every input and button has computed font-size >= 16px {bad}")
                n = pg.evaluate("document.querySelectorAll('input, button').length")
                check(n > 15, f"checked {n} controls")
                check(pg.get_attribute('#viewSeg button[data-v="all"]', "aria-pressed") == "true", "chart starts on All")
                # live update: change Rate B
                pg.fill("#rB", "6"); pg.wait_for_timeout(120)
                check("$2,086.44" in pg.inner_text("#cmp"), "typing Rate B 6 updates the readout (2,086.44)")
                pg.fill("#rA", "7"); pg.wait_for_timeout(120)
                check("$2,315.25" in pg.inner_text("#cmp"), "typing Rate A 7 updates the readout (2,315.25)")
                pg.fill("#rA", "7.8"); pg.fill("#rB", "7.125"); pg.wait_for_timeout(120)
                pg.fill("#ext", "300"); pg.wait_for_timeout(120)
                check("extra" in pg.inner_text("#cmp"), "extra payment shows in the monthly total")
                pg.fill("#ext", "0"); pg.fill("#esc", "400"); pg.wait_for_timeout(120)
                check("$2,905.15" in pg.inner_text("#cmp"), "escrow adds to the monthly total only (2,905.15)")
                pg.fill("#esc", "0")
                r = pg.evaluate("""() => { const a = document.querySelector('#keepOff'), b = document.querySelector('#keepOn');
                    return [a.type, b.type, a.checked, b.checked, b.getBoundingClientRect().top > a.getBoundingClientRect().bottom]; }""")
                check(r == ["radio", "radio", True, False, True], f"keep switch is two stacked radios, lower payment selected {r}")
                pg.click("#keepOn"); pg.wait_for_timeout(120)
                check(pg.is_visible("#keepBox") and "sooner" in pg.inner_text("#keepBox"), "keep-paying toggle shows payoff speedup")
                kb = pg.inner_text("#keepBox")
                check("$160.61" in kb and "goes straight to principal" in kb and "chart and table below now show" in kb and "$2,505.15" in kb,
                      f"keep-paying sentence names the $160.61 difference and the chart: {kb[:90]!r}")
                check("$160.61 a month less than at 7.8%" in pg.inner_text("#keepHint"), "hint with the switch on states the $160.61 difference")
                pg.click("#keepOff"); pg.wait_for_timeout(120)
                hint = pg.inner_text("#keepHint")
                check("At 7.125% your payment is $160.61 a month less than at 7.8%." in hint, f"default hint states the $160.61 difference: {hint[:80]!r}")
                check(not pg.is_visible("#keepBox"), "keep box is hidden with the switch off")
                # Rate B not lower than Rate A: no negative extra payment
                pg.fill("#rB", "8.5"); pg.wait_for_timeout(120)
                check("more than" in pg.inner_text("#keepHint") and "-$" not in pg.inner_text("#keepHint"), "Rate B higher: hint says more, no negative amount")
                pg.click("#keepOn"); pg.wait_for_timeout(120)
                check("nothing extra" in pg.inner_text("#keepBox") and "-$" not in pg.inner_text("#keepBox"), "Rate B higher with switch on: nothing-extra sentence")
                pg.fill("#rB", "7.8"); pg.wait_for_timeout(120)
                check("the same as" in pg.inner_text("#keepHint"), "equal rates: hint says the same")
                pg.click("#keepOff"); pg.fill("#rB", "7.125"); pg.wait_for_timeout(120)
                # table: expand year 1 -> 12 monthly rows
                pg.click("summary"); rows = pg.evaluate("document.querySelectorAll('#tbl tbody > tr:not(.sub)').length")
                check(rows == 30, f"table has 30 year rows ({rows})")
                pg.click('.exp[data-y="1"]'); vis = pg.evaluate("[...document.querySelectorAll('tr.sub[data-p=\"1\"]')].filter(r=>!r.hidden).length")
                check(vis == 12, f"expanding a year shows 12 monthly rows ({vis})")
                pg.click('.exp[data-y="1"]')
                # chart: 4 views and hover
                for v in ("int", "pri", "all", "bal"):
                    pg.click(f'#viewSeg button[data-v="{v}"]'); pg.wait_for_timeout(80)
                box = pg.locator("#chart").bounding_box()
                pg.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5); pg.wait_for_timeout(80)
                ro = pg.inner_text("#readout")
                check("Rate A" in ro and "Rate B" in ro and "month" in ro, f"hover readout shows both rates: {ro[:80]!r}")
                pg.mouse.move(0, 0)
            # reset state before screenshots
            pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_selector("#cmp b")
            pg.click('#viewSeg button[data-v="all"]'); pg.wait_for_timeout(100)
            ovf = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(ovf <= 0, f"{tag}: no sideways overflow ({ovf}px)")
            if shots and (scheme == "light" or name in ("phone", "desktop")):
                pg.screenshot(path=str(shots / f"{name}-{scheme}.png"), full_page=True)
            ctx.close()
    b.close()
print("\nFAILED" if fails else "\nALL PASSED"); sys.exit(1 if fails else 0)
