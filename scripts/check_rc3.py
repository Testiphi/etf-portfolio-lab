"""First visit, keyboard navigation and print output in disposable contexts."""


def verify_rc3(browser, origin, engine, out, capture=False):
    errors = []
    for mobile in (False, True):
        ctx = browser.new_context(
            viewport={"width": 320 if mobile else 1366, "height": 800},
            has_touch=mobile,
            locale="zh-CN",
        )
        ctx.on("weberror", lambda e: errors.append(str(e.error)))
        ctx.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
        ctx.set_default_timeout(10000)
        p = ctx.new_page()

        def ready():
            p.wait_for_selector("#output[aria-busy=false]:not([hidden])")

        def enter(target):
            p.focus(target)
            p.keyboard.press("Enter")

        def printed(label):
            p.emulate_media(media="print")
            p.evaluate("window.dispatchEvent(new Event('beforeprint'))")
            report = p.locator("#printReport")
            assert report.is_visible()
            assert not p.locator("#studio").is_visible()
            n = p.locator("#legend [data-toggle]").count()
            assert report.locator(":scope > svg polyline").count() == 2 * n
            assert p.input_value("#name") in report.inner_text()
            assert report.locator("table").count() == 2
            p.evaluate("window.dispatchEvent(new Event('afterprint'))")
            if engine == "chromium":
                opts = {"path": out / (label + ".pdf")} if capture else {}
                assert p.pdf(prefer_css_page_size=True, **opts).startswith(b"%PDF")
            p.emulate_media(media="screen")
            assert report.count() == 0
            assert p.locator("#studio").is_visible()

        try:
            p.goto(origin + "lab.html")
            ready()
            assert p.locator("#welcome").is_visible()
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if capture and engine == "chromium":
                p.screenshot(
                    path=out / ("welcome-mobile.png" if mobile else "welcome.png")
                )
            if mobile:
                p.tap("#startEmpty")
                p.wait_for_selector("#search:focus")
                p.fill("#search", "510300")
                p.locator("#matches button").first.tap()
                ready()
                assert p.locator("#holdings article").count() == 1
            else:
                p.keyboard.press("Tab")
                p.wait_for_selector(".skip:focus")
                p.keyboard.press("Enter")
                p.wait_for_selector("#main:focus")
                printed("single")
                enter("#tryExample")
                ready()
                p.wait_for_selector("#holdings input[type=range]:focus")
                p.keyboard.press("ArrowLeft")
                p.keyboard.press("Tab")
                ready()
                enter('[data-op="lock"]')
                p.wait_for_selector('[data-op="lock"]:focus[aria-pressed=true]')
                p.keyboard.press("Enter")
                enter('[data-period="12"]')
                ready()
                p.wait_for_selector('[data-period="12"]:focus[aria-pressed=true]')
                curve = p.locator("#curve")
                curve.press("Home")
                assert curve.get_attribute("aria-valuenow") == "1"
                curve.press("ArrowRight")
                assert curve.get_attribute("aria-valuenow") == "2"
                curve.press("End")
                assert curve.get_attribute("aria-valuenow") == curve.get_attribute(
                    "aria-valuemax"
                )
                assert "回撤" in curve.get_attribute("aria-valuetext")
                curve.press("Escape")
                assert p.locator("#tip").is_hidden()
                printed("compare")
                for index in (1, 2):
                    enter(f'[data-index="{index}"]')
                    ready()
                    assert p.locator(
                        f'[data-index="{index}"]:focus[aria-pressed=true]'
                    ).count()
                assert p.locator("#allocation th").count() == 5
                printed("four")
                enter('[data-period="1"]')
                ready()
                assert p.locator("#annualNote").is_visible()
                printed("month")
            p.reload()
            ready()
            assert p.locator("#welcome").is_hidden()
        finally:
            ctx.close()
    assert not errors, errors
