"""Portable browser acceptance. No credentials, external network or market database required."""

import argparse
import functools
from http.server import ThreadingHTTPServer
import json
import os
import threading

from playwright.sync_api import sync_playwright
from check_rc2 import verify_rc2
from check_rc3 import verify_rc3
from check_studio import DOCS, PREFIX, Handler, OUT

WIDTHS = [320, 375, 390, 768, 1024, 1366, 1440]


def check(api, name, origin, capture):
    engine = getattr(api, name)
    browser = engine.launch(executable_path=os.getenv(name.upper() + "_PATH"))
    errors = []
    context = browser.new_context(locale="zh-CN", reduced_motion="reduce")
    context.on("weberror", lambda e: errors.append(str(e.error)))
    context.on("requestfailed", lambda r: errors.append(r.url))
    context.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    context.on(
        "console", lambda m: errors.append(m.text) if m.type == "error" else None
    )
    page = context.new_page()
    page.set_default_timeout(12000)

    def wait():
        page.wait_for_function("""()=>window.labTimings?.samples.length &&
            document.querySelector('#output[aria-busy=false]:not([hidden])')""")

    def width(w, view):
        page.set_viewport_size({"width": w, "height": 900})
        page.wait_for_timeout(110)
        span = page.evaluate("document.documentElement.scrollWidth")
        assert span <= w, (name, w, span, view)
        if capture and w in (390, 1366) and view == "charts":
            page.screenshot(path=OUT / f"{name}-{w}.png", full_page=True)

    def check_math():
        page.locator("#method").evaluate("el=>el.closest('details').open=true")
        panel = page.locator("details:has(> #method) .math-notes")
        panel.locator("summary").click()
        assert panel.locator("math").count() >= 6
        assert panel.locator("mfrac").first.is_visible()
        width(320, "formulas")
        panel.locator("summary").click()

    try:
        page.goto((DOCS / "concepts.html").as_uri())
        assert page.locator(".topic .formula").count() == 29
        page.locator(".topic").evaluate_all("ds=>ds.forEach(d=>d.open=true)")
        for w in WIDTHS:
            width(w, "concepts")
            assert page.locator(".topic math").evaluate_all(
                """ms=>ms.length>=29 && ms.every(m=>m.getBoundingClientRect().height>5
                && m.querySelector('annotation') && !m.querySelector('merror'))"""
            )
        page.goto(origin + "lab.html")
        wait()
        assert page.evaluate("labTimings.mode") == "Worker"
        check_math()
        page.click("#health summary")
        assert page.locator("#healthTable tbody tr").count() == 14
        width(320, "health")
        page.click("#health summary")
        for view in ["charts", "research", "events", "riskLab", "chainLab"]:
            page.click(f'[data-tool="{view}"]')
            if view == "research":
                page.click("#solve")
                page.wait_for_selector("#researchOutput:not([hidden])")
                assert page.locator("#history tbody tr").count() > 1
            if view == "events":
                page.fill("#eventSearch", "515180")
                page.wait_for_selector("#stories article")
            if view == "chainLab":
                page.wait_for_selector("#surface tbody tr")
                assert page.locator("#chainRows tbody tr").count() > 0
            if view == "riskLab":
                page.wait_for_selector("#penetration tbody tr")
            for w in WIDTHS:
                width(w, view)
        page.click('[data-tool="charts"]')
        page.wait_for_function(
            """()=>{const c=document.querySelector('#curve');return c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(x=>x)}"""
        )
        page.click("#trial")
        wait()
        assert page.locator("#stats tbody tr").count() == 3
        before = page.locator("#stats tbody tr").first.inner_text()
        weight = page.locator("#holdings input[type=number]").first
        weight.fill("45")
        weight.press("Tab")
        wait()
        assert "百分点" in page.inner_text("#difference")
        assert before == page.locator("#stats tbody tr").first.inner_text()
        page.click("#defaults")
        page.click("#cancelReset")
        assert page.locator("#picker option").count() == 5
        page.click("#defaults")
        page.click("#acceptReset")
        wait()
        page.click("#create")
        for k in ["510300", "518880"]:
            if k == "518880":
                page.click("#add")
            page.fill("#search", k)
            page.locator("#matches button").first.click()
        first = page.locator("#holdings input[type=number]").first
        first.fill("62")
        first.press("Tab")
        wait()
        assert page.locator("#holdings input[type=number]").last.input_value() == "38"
        page.click("#compare")
        wait()
        for w in WIDTHS:
            width(w, "compare")
        page.click("#share")
        link = page.input_value("#url")
        assert "#share=" in link and "name" not in link
        page.reload()
        wait()
        assert first.input_value() == "62"
        page.goto("about:blank")
        page.goto(link)
        wait()
        assert page.input_value("#name").startswith("分享组合")
        page.goto(origin + "index.html")
        page.wait_for_selector('[data-lab-drawn="1"]')
        page.goto((DOCS / "lab.html").as_uri())
        wait()
        assert page.evaluate("labTimings.mode") == "主线程"
        from build_demo import OUT as DIST, build

        build()
        demo = (DIST / "ETF-Lab-Demo.html").resolve().as_uri()
        requests = []
        page.on("request", lambda r: requests.append(r.url))
        page.goto(demo)
        wait()
        check_math()
        assert page.locator("#share").is_hidden()
        assert "非真实行情" in page.inner_text("body")
        for w in WIDTHS:
            width(w, "demo")
        if capture and name == "chromium":
            page.screenshot(path=OUT / "demo.png", full_page=True)
        page.click("#trial")
        weight.fill("35")
        weight.press("Tab")
        wait()
        assert "百分点" in page.inner_text("#difference")
        page.click('[data-tool="research"]')
        page.click("#solve")
        page.wait_for_selector("#researchOutput:not([hidden])")
        # Firefox may not emit a request for the local document itself.
        assert page.url == demo
        assert all(link == demo for link in requests), requests
        assert page.evaluate("performance.getEntriesByType('resource').length") == 0
        verify_rc2(browser, origin, name, OUT, capture)
        verify_rc3(browser, origin, name, OUT, capture)
        assert not errors, errors
        print(
            json.dumps(
                dict(
                    engine=name, version=browser.version, widths=WIDTHS, status="passed"
                )
            )
        )
    finally:
        if errors:
            print(errors[:5])
        browser.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("engine", choices=["chromium", "firefox", "webkit", "all"])
    p.add_argument("--capture", action="store_true")
    args = p.parse_args()
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=str(DOCS))
    ) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as api:
                for name in (
                    ["chromium", "firefox", "webkit"]
                    if args.engine == "all"
                    else [args.engine]
                ):
                    check(
                        api,
                        name,
                        f"http://127.0.0.1:{server.server_port}" + PREFIX,
                        args.capture,
                    )
        finally:
            server.shutdown()
