"""Optional Playwright smoke test against an isolated running demo."""

import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
    page = b.new_page(viewport=dict(width=1440, height=960), reduced_motion="reduce")
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script("""
    window.SpeechRecognition=class {
        start(){
            this.onstart()
            if(window.micOK) this.onresult({results:[[{transcript:'masala dosa'}]]})
            else this.onerror({error:'not-allowed'})
            this.onend()
        }
    }
    """)
    page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8000"), wait_until="networkidle")
    page.evaluate("sessionStorage.token='expired'")
    page.reload(wait_until="networkidle")
    page.wait_for_selector(".card")
    for w in (360, 390, 768, 980, 1280):
        page.set_viewport_size(dict(width=w, height=830))
        assert page.evaluate("document.documentElement.scrollWidth") <= w
    page.click("#voice")
    assert "Allow microphone" in page.inner_text("#hint")
    page.evaluate("window.micOK=true")
    page.click("#voice")
    assert (
        page.input_value("#message") == "masala dosa"
        and not page.locator(".me").count()
    )
    page.click("#filters")
    page.fill("#lookup", "masala dosa")
    page.locator(".dishName").first.click()
    page.click("#detail .primary")
    page.wait_for_selector('#count:text-is("1")')
    page.click("#clear")
    page.wait_for_selector('#count:text-is("0")')
    page.click("#reset")
    page.click("#filters")
    page.click("#account")
    page.fill("[name=address]", "Demo street")
    with page.expect_navigation(wait_until="networkidle"):
        page.click("#save")
    page.wait_for_selector(".card")

    def send(t):
        page.fill("#message", t)
        page.press("#message", "Enter")
        page.wait_for_selector("#send:enabled")

    send("spicy paneer")
    assert "Demo street" in page.inner_text("#bill")
    page.click(".step button:last-child")
    page.wait_for_selector('#count:text-is("2")')
    assert page.locator(".actions").count() == 0
    send("yes")
    assert "no longer current" in page.inner_text("#feed")
    send("swap the paneer for something less spicy")
    page.click(".actions .primary")
    page.wait_for_selector("#send:enabled")
    if page.locator(".actions .primary").count():
        page.click(".actions .primary")
    page.wait_for_selector("#tracking:visible")
    page.reload(wait_until="domcontentloaded")
    page.wait_for_selector("#tracking:visible")
    page.on("dialog", lambda d: d.accept())
    page.click('#tracking button:text-is("Cancel order")')
    page.wait_for_selector('#tracking :text("Cancelled")')
    send("show me something spicy")
    page.locator(".choices button").first.click()
    page.wait_for_selector(".actions")
    page.click("#clear")
    page.wait_for_selector('#count:text-is("0")')
    send("show me spicy food under ₹300")
    page.click(".choices .small")
    page.wait_for_selector("#send:enabled")
    send("choose 3")
    send("no")
    send("show dishes")
    send("desserts")
    send("gulab jamun")
    assert "Gulab Jamun" in page.inner_text(".choices")
    page.locator(".choices .add").first.click()
    page.wait_for_selector('.actions :text("Switch cart")')
    assert "Gulab Jamun" not in page.inner_text("#lines")
    page.click(".actions .primary")
    page.wait_for_selector('.actions :text("Yes, confirm")')
    assert "Gulab Jamun" in page.inner_text("#lines")
    assert "Gulab Jamun" in page.inner_text("#feed")
    page.click("#clear")
    page.wait_for_selector('#count:text-is("0")')
    page.click("#dismiss")
    assert page.get_attribute("#motion", "title") == "Play animation"
    page.emulate_media(reduced_motion="no-preference")
    page.wait_for_selector('#motion[title="Pause animation"]')
    page.locator("#featured").scroll_into_view_if_needed()
    page.mouse.move(10, 10)
    assert "Animated Home" in page.title()
    assert page.locator("#pages .pageDot").count() == 4
    page.wait_for_selector('#hero[data-flavour="fire"] .dishFrame:not(.outgoing)')
    assert "Hakka Noodles" in page.inner_text("#featureName")
    page.click("#motion")
    assert page.get_attribute("#motion", "title") == "Play animation"
    page.click("#offers")
    page.wait_for_selector("#sheet .voucher")
    page.click("#sheetClose")
    page.click("#restaurants")
    page.locator(".place").first.click()
    page.wait_for_selector(".menuRow")
    page.fill("[name=menuQuery]", "zzzzzz")
    assert "No matching dishes" in page.inner_text("#sheet")
    page.click("#sheetClose")
    page.click("#searchTop")
    page.fill("#lookup", "masala dosa")
    page.locator(".card .add").first.click()
    page.wait_for_selector('#count:text-is("1")')
    page.set_viewport_size(dict(width=390, height=844))
    page.click("#mobile")
    page.click("#preview")
    page.select_option("[name=coupon]", "GENIE15")
    page.fill("[name=instructions]", "Please ring twice")
    page.click("#sheet .edit")
    page.fill("#sheet input[name=street]", "42 Demo Road")
    page.click("#sheet .primary")
    page.wait_for_selector("#sheet.checkout")
    assert "42 Demo Road" in page.inner_text("#sheet")
    assert page.input_value("[name=instructions]") == "Please ring twice"
    assert page.input_value("[name=coupon]") == "GENIE15"
    page.click("#sheet .primary")
    page.wait_for_selector(".actions .primary")
    assert "GENIE15" in page.inner_text("#feed")
    page.click(".actions .primary")
    page.wait_for_selector("#tracking .ride")
    page.click("#tracking .viewBill")
    receipt = page.inner_text("#sheet")
    for expected in ["42 Demo Road", "GENIE15", "Please ring twice"]:
        assert expected in receipt, receipt
    assert not errors, errors
    print("Browser smoke test passed")
    b.close()
