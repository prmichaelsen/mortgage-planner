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
            if name == "phone" and scheme == "light":
                # ---- refinance offset bar ----
                pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_selector("#cmp b")
                check(pg.inner_text("#offLbl") == "When does the refi happen?", "offset bar is labelled 'When does the refi happen?'")
                check(pg.input_value("#off") == "0" and "Year 0, month 0" in pg.inner_text("#offTxt"), "offset starts at 0 with year and month beside the bar")
                check("both loans start together" in pg.inner_text("#offHint"), "offset 0 hint says both loans start together")
                check(pg.get_attribute("#off", "max") == "360", "offset bar runs 0 to the loan term in months (360)")
                sz = pg.evaluate("""() => { const r = document.querySelector('#off').getBoundingClientRect(), a = document.querySelector('#offPlus').getBoundingClientRect();
                    return [r.height, a.width, a.height]; }""")
                check(sz[0] >= 28 and sz[1] >= 40 and sz[2] >= 40, f"offset bar and step buttons are touch-sized {sz}")
                # touch-style drag with the pointer: from the left end to the middle
                pg.locator("#off").scroll_into_view_if_needed(); box = pg.locator("#off").bounding_box()
                pg.mouse.move(box["x"] + 4, box["y"] + box["height"] / 2); pg.mouse.down()
                pg.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] / 2, steps=8); pg.mouse.up(); pg.wait_for_timeout(150)
                v = int(pg.input_value("#off"))
                check(120 <= v <= 240, f"dragging the bar to the middle sets about month 180 (got {v})")
                check(f"Year {v // 12}, month {v % 12}" in pg.inner_text("#offTxt"), "text beside the bar follows the drag")
                check("Refi" in pg.text_content("#chart") and pg.locator("#chart line[stroke-dasharray=\"5 4\"]").count() == 1, "chart has the offset marker line")
                # exact month: 60 -> year 5 month 0; payments against the formula
                def bal_after(P, rate, n_paid, years=30):
                    r = rate / 1200; n = years * 12; pay = round(P * r / (1 - (1 + r) ** -n), 2); b = P
                    for _ in range(n_paid): b = b * (1 + r) - pay
                    return b
                pg.evaluate("() => { const o = document.querySelector('#off'); o.value = 60; o.dispatchEvent(new Event('input', {bubbles: true})); }"); pg.wait_for_timeout(150)
                check("Year 5, month 0" in pg.inner_text("#offTxt"), "offset 60 reads Year 5, month 0")
                b60 = bal_after(348000, 7.8, 60); r = 7.125 / 1200
                pay = round(b60 * r / (1 - (1 + r) ** -360), 2)
                txt = pg.inner_text("#cmp")
                check(f"${pay:,.2f}" in txt and "$2,505.15" in txt, f"offset 60: new payment {pay:,.2f} on the Rate A balance after 60 months")
                low = txt.lower(); check("keep rate a" in low and "refi to rate b" in low and "break-even" not in low, "offset 60 headings; no break-even without closing costs")
                check(f"${b60:,.0f}" in pg.inner_text("#offHint"), f"hint names the balance moved to Rate B ({b60:,.0f})")
                check("Refi to Rate B" in pg.text_content("#tbl"), "table header names the refinance path")
                pg.click("#offPlus"); pg.wait_for_timeout(100)
                check(pg.input_value("#off") == "61" and "Year 5, month 1" in pg.inner_text("#offTxt"), "plus button moves one month")
                pg.click("#offMinus"); pg.click("#offMinus"); pg.wait_for_timeout(100)
                check(pg.input_value("#off") == "59", "minus button moves one month back")
                pg.evaluate("() => { const o = document.querySelector('#off'); o.value = 60; o.dispatchEvent(new Event('input', {bubbles: true})); }")
                pg.fill("#cc", "6,000"); pg.fill("#nt", "25"); pg.wait_for_timeout(150)
                txt = pg.inner_text("#cmp")
                check("break-even" in txt.lower() and "after the refi" in txt, f"closing costs above 0 show a break-even row")
                check(pg.input_value("#cc") == "6,000", "closing costs field formats with commas")
                check("incl. closing costs" in txt, "total paid notes the closing costs")
                # table: first Rate B payment row
                pg.click("summary"); pg.click('.exp[data-y="6"]'); pg.wait_for_timeout(100)
                check("first Rate B payment" in pg.inner_text("#tbl"), "year 6 months mark the first Rate B payment")
                pg.click("summary")
                # persistence: inputs come back, chart still opens on All
                pg.click('#viewSeg button[data-v="int"]'); pg.wait_for_timeout(100)
                pg.reload(); pg.wait_for_selector("#cmp b")
                check(pg.input_value("#off") == "60" and pg.input_value("#cc") == "6,000" and pg.input_value("#nt") == "25", "offset, closing costs and new term survive a reload")
                check(pg.get_attribute('#viewSeg button[data-v="all"]', "aria-pressed") == "true", "chart opens on All after the reload")
                bad = pg.evaluate("""() => [...document.querySelectorAll('input, select, textarea, button')]
                    .map(e => [e.id || e.className || e.tagName, parseFloat(getComputedStyle(e).fontSize)]).filter(x => x[1] < 16)""")
                check(not bad, f"all controls still >= 16px with the refi controls {bad}")
                # term shorter than the offset clamps it
                pg.fill("#yrs", "5"); pg.wait_for_timeout(150)
                check(pg.input_value("#off") == "60" and pg.get_attribute("#off", "max") == "60", "offset clamps to the loan term")
                pg.fill("#yrs", "30"); pg.wait_for_timeout(100)
            if name in ("phone", "desktop") and scheme == "light":
                # ---- refi bar placement, and no page jump while it is dragged ----
                pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_selector("#cmp b")
                where = pg.evaluate("() => document.querySelector('#offsetBox').closest('aside') ? 'left' : 'main'")
                check(where == ("left" if name == "desktop" else "main"), f"{tag}: refi bar sits in the {'left column' if name == 'desktop' else 'main column above the chart'} ({where})")
                if name == "phone":
                    check(pg.evaluate("() => document.querySelector('#offsetBox').nextElementSibling.querySelector('#chart') !== null"), f"{tag}: refi bar sits directly above the chart")
                tops = pg.evaluate("""async () => { const o = document.querySelector('#off'), out = [];
                    const pos = () => { const y = scrollY; return [o, document.querySelector('#chart')].map(e => Math.round(e.getBoundingClientRect().top + y)).join(','); };
                    for (const v of [0, 1, 7, 60, 125, 240, 359, 360, 12, 0]) { o.value = v; o.dispatchEvent(new Event('input', {bubbles: true}));
                      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); out.push(pos()); }
                    return out; }""")
                check(len(set(tops)) == 1, f"{tag}: refi bar and chart do not move while the bar is dragged {sorted(set(tops))}")
                pg.fill("#cc", "6000"); pg.wait_for_timeout(150)
                check("Year 0, month 0" in pg.inner_text("#offTxt") and pg.evaluate("document.querySelector('#offHint').style.minHeight") == "", f"{tag}: typing in another field releases the held heights")
                pg.fill("#cc", "0"); pg.wait_for_timeout(100)
            # reset state before screenshots
            pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_selector("#cmp b")
            pg.click('#viewSeg button[data-v="all"]'); pg.wait_for_timeout(100)
            ovf = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(ovf <= 0, f"{tag}: no sideways overflow ({ovf}px)")
            if shots and (scheme == "light" or name in ("phone", "desktop")):
                pg.screenshot(path=str(shots / f"{name}-{scheme}.png"), full_page=True)
            pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_selector("#cmp b")
            pg.evaluate("() => { const o = document.querySelector('#off'); o.value = 60; o.dispatchEvent(new Event('input', {bubbles: true})); }")
            pg.fill("#cc", "6000"); pg.wait_for_timeout(150)
            pg.click("summary"); pg.click('.exp[data-y="6"]'); pg.wait_for_timeout(100)
            ovf = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(ovf <= 0, f"{tag}: no sideways overflow with a refinance at month 60 ({ovf}px)")
            if shots and (scheme == "light" or name in ("phone", "desktop")):
                pg.screenshot(path=str(shots / f"refi-{name}-{scheme}.png"), full_page=True)
            ctx.close()
    b.close()
print("\nFAILED" if fails else "\nALL PASSED"); sys.exit(1 if fails else 0)
