"""Local acceptance: run with Playwright + Chromium, optionally set CHROMIUM_PATH."""

import functools
import http.server
import json
import os
import statistics
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "assets" / "rc1"
OUT.mkdir(exist_ok=True, parents=True)
PREFIX = "/etf-portfolio-lab/"


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if not self.path.startswith(PREFIX):
            self.send_error(404)
            return
        self.path = "/" + self.path[len(PREFIX) :]
        super().do_GET()


def stats(nums):
    return [
        round(statistics.median(nums), 3),
        round(sorted(nums)[int(0.95 * len(nums) + 0.999) - 1], 3),
    ]


def run(browser, url):
    errors = []
    context = browser.new_context(
        viewport=dict(width=1440, height=1020), locale="zh-CN"
    )
    context.on("weberror", lambda e: errors.append(str(e.error)))
    context.on(
        "console", lambda m: errors.append(m.text) if m.type == "error" else None
    )
    context.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    context.on("requestfailed", lambda r: errors.append(r.url))
    page = context.new_page()
    page.set_default_timeout(6000)

    def wait():
        page.wait_for_function(
            "()=>!!window.labTimings?.samples.length && !output.hidden && output.getAttribute('aria-busy')==='false'"
        )

    def snap(name):
        page.mouse.move(1, 1)
        page.wait_for_timeout(110)
        page.screenshot(path=OUT / (name + ".png"), full_page=True)

    def click(selector):
        page.locator(selector).first.click()

    def width(w):
        page.set_viewport_size(dict(width=w, height=920 if w < 1000 else 1020))
        page.wait_for_timeout(70)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            w,
            page.evaluate("document.documentElement.scrollWidth"),
        )

    def memory():
        cdp.send("HeapProfiler.collectGarbage")
        return dict(
            cdp.send("Memory.getDOMCounters"),
            heap=cdp.send("Runtime.getHeapUsage")["usedSize"],
        )

    result = {"browser": browser.version}
    cdp = context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cold, parse, old = [], [], []
    for _ in range(10):
        page.goto(url + "index.html")
        page.wait_for_selector('[data-lab-drawn="1"]')
        old.append(page.evaluate("performance.now()"))
        page.goto(url + "lab.html")
        wait()
        assert page.evaluate("labTimings.mode") == "Worker"
        cold.append(page.evaluate("performance.now()"))
        parse.append(page.evaluate("labTimings.parse"))
    result.update(static_ready=stats(old), studio_ready=stats(cold), parse=stats(parse))
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": False})
    warm = []
    for _ in range(10):
        page.reload()
        wait()
        warm.append(page.evaluate("performance.now()"))
    result["reload_ready"] = stats(warm)
    snap("editor")
    click("#trial")
    wait()
    page.locator("#holdings input[type=number]").first.fill("35")
    page.locator("#holdings input[type=number]").first.press("Tab")
    wait()
    snap("trial")
    click("#defaults")
    click("#acceptReset")
    wait()
    click("#health > summary")
    assert page.locator("#healthTable tbody tr").count() == 14
    page.locator("#health").screenshot(path=OUT / "audit.png")
    click("#health > summary")
    for name, selector in (
        ("events", "#events"),
        ("risk", "#riskLab"),
        ("chain", "#chainLab"),
    ):
        click(f'[data-tool="{selector[1:]}"]')
        for w in (320, 375, 390, 768, 1024, 1366, 1440):
            width(w)
            if w in (390, 1440):
                page.locator(selector).screenshot(path=OUT / f"{name}-{w}.png")
        if name == "chain":
            assert page.locator("#surface tbody tr").count() >= 1
            page.select_option("#expiry", index=0)
            page.select_option("#side", "P")
            code = page.locator(
                "#chainRows tbody tr:first-child td:first-child"
            ).inner_text()
            page.fill("#strike", code.split("-")[-1])
            assert page.locator("#chainRows tbody tr").count() == 1
        if name == "events":
            assert page.locator("#stories article").count()
            click("#showMore")
            assert page.locator("#stories article").count() == 12
            page.select_option("#kind", "公告")
            page.fill("#eventSearch", "515180")
            assert page.locator("#stories article").count() == 1
            assert "0.061" in page.inner_text("#stories")
            page.fill("#eventSearch", "货币政策")
            assert page.locator("#stories article").count()
        if name == "risk":
            assert page.locator("#penetration tbody tr").count() == 10
            page.fill("#s-gold", "10")
            assert "10.00%" in page.inner_text("#shockResult")
        click('[data-tool="charts"]')
    page.evaluate("window.scrollTo(0,0)")
    click('[data-tool="research"]')
    solve_times = []
    for _ in range(12):
        t = time.perf_counter()
        click("#solve")
        page.wait_for_selector("#researchOutput:not([hidden])")
        solve_times.append((time.perf_counter() - t) * 1000)
    result["research_click_to_visible"] = stats(solve_times)
    assert (
        page.locator("#history tbody tr").count()
        == (
            int(page.inner_text("#coverage").split("·")[2].strip().split()[0])
            - 1
            - 252
            + 62
        )
        // 63
    )
    page.select_option("#strategy", "parity")
    assert "33.33%" in page.inner_text("#weights")
    for w in (320, 375, 390, 768, 1024, 1366, 1440):
        width(w)
        if w in (390, 1440):
            page.locator("#research").screenshot(path=OUT / f"research-{w}.png")
    click("#advanced > summary")
    page.fill("#max", "25")
    assert page.is_hidden("#researchOutput")
    click("#solve")
    page.wait_for_function("()=>notice.textContent.includes('不可行')")
    page.fill("#max", "70")
    page.select_option("#step", "0")
    click("#solve")
    page.wait_for_selector("#researchOutput:not([hidden])")
    assert page.locator("#history tbody tr").count() == 1
    click("#apply")
    wait()
    assert page.locator("#stats tbody tr").count() == 3
    assert "最小方差" in page.inner_text("#stats")
    assert "100%" in page.inner_text("#balance")
    click("#defaults")
    click("#acceptReset")
    wait()
    # Test a real copy from the existing report.
    page.goto(url + "index.html")
    page.wait_for_selector('[data-lab-drawn="1"]')
    click(".clone:visible")
    wait()
    assert page.locator("#picker option").count() == 5
    click("#defaults")
    click("#acceptReset")
    wait()
    start = time.monotonic()
    click("#create")
    page.fill("#search", "510300")
    click("#matches button")
    click("#add")
    page.select_option("#category", label="债券")
    click("#matches button")
    page.fill("#name", "private-check")
    page.locator("#name").press("Tab")
    first = page.locator("#holdings input[type=number]").first
    first.fill("72.25")
    first.press("Tab")
    wait()
    assert page.locator("#holdings input[type=number]").last.input_value() == "27.75"
    result["create_seconds"] = round(time.monotonic() - start, 2)
    click("[data-op=lock]")
    click("#equal")
    assert first.input_value() == "72.25"
    click("[data-op=lock]")
    click("[data-op=replace]")
    page.fill("#search", "黄金")
    click("#matches button")
    assert page.locator("[data-op=replace]").first.inner_text().startswith("518880")
    click("[data-op=remove]")
    click("#undo")
    click("#redo")
    click("#undo")
    click("#auto")
    first.fill("99")
    first.press("Tab")
    assert page.locator("#output").is_hidden()
    click("#normalize")
    wait()
    click("#auto")
    for period in ("1", "3", "6", "12", "36", "60", "ytd", "all"):
        click('[data-period="' + period + '"]')
        wait()
    page.fill("#start", "2024-01-06")
    page.fill("#end", "2024-01-07")
    page.wait_for_selector("#message:not(:empty)")
    assert page.locator("#output").is_hidden()
    page.fill("#end", "2025-01-05")
    wait()
    assert "2024-01-08" in page.inner_text("#coverage")
    page.select_option("#benchmark", "i000905")
    page.select_option("#policy", "never")
    wait()
    page.reload()
    wait()
    assert page.input_value("#name") == "private-check"
    page.close()
    page = context.new_page()
    page.goto(url + "lab.html")
    wait()
    assert (
        page.input_value("#name") == "private-check"
        and page.input_value("#policy") == "never"
    )
    click("#share")
    link = page.input_value("#url")
    assert "private" not in link and "name" not in link and "#share=" in link
    page.goto("about:blank")
    page.goto(link)
    wait()
    assert page.input_value("#name") == "分享组合 1"
    assert (
        page.evaluate("JSON.parse(localStorage['etf-lab:workspace:2']).list.length")
        == 5
    )
    page.evaluate("localStorage.setItem('etf-lab:workspace:2','{bad')")
    page.goto("about:blank")
    page.goto(url + "lab.html")
    wait()
    assert "默认" in page.inner_text("#alert")
    page.reload()
    wait()
    for w in [320, 375, 390, 768, 1024, 1366, 1440]:
        width(w)
        assert page.evaluate(
            "curve.getContext('2d').getImageData(0,0,curve.width,curve.height).data.some(x=>x)"
        )
        if w == 390:
            snap("phone")
    page.locator("#curve").hover()
    assert page.locator("#tip").is_visible()
    click("#legend [data-focus]")
    assert page.locator("#legend .off").count() == 1
    page.locator("#legend > button").click()
    # Browser stress and instrumentation. Wait for each worker reply except in burst tests.
    cdp = context.new_cdp_session(page)
    page.evaluate("""() => {
      window.longs=[];
      new PerformanceObserver(list=>longs.push(...list.getEntries().map(x=>x.duration))).observe({type:'longtask'});
    }""")
    result["before"] = memory()
    for mode in ["single", "four"]:
        if mode == "four":
            click("#compare")
            click('[data-index="2"]')
            click('[data-index="3"]')
            wait()
            for w in (320, 390, 768, 1024, 1366, 1440):
                width(w)
                if w == 390:
                    snap("phone-compare")
            snap("compare")
        samples = page.evaluate("""async () => {
          const ticks=[], samples=[], slider=document.querySelector('[type=range]');
          for(let i=0;i<50;i++){
            const id=output.dataset.generation, t=performance.now();
            slider.value=21+i%16;
            slider.dispatchEvent(new Event('input',{bubbles:true}));
            slider.dispatchEvent(new Event('change',{bubbles:true}));
            const immediate=performance.now()-t;
            await new Promise(requestAnimationFrame);
            const frame=performance.now()-t;
            while(id===output.dataset.generation) {
              if(performance.now()-t>5000) throw Error('worker update timeout');
              await new Promise(requestAnimationFrame);
            }
            samples.push({...labTimings.samples.at(-1),immediate,frame});
          }
          return samples;
        }""")
        result[mode] = {k: stats([s[k] for s in samples]) for k in samples[0]}
    page.select_option("#picker", "0")
    wait()
    result["ordinary_long_ms"] = page.evaluate("longs.splice(0)")
    page.evaluate("""async ()=>{for(let i=0;i<60;i++){document.querySelector('#copy').click();document.querySelector('#delete').click()}
      for(let i=0;i<80;i++)document.querySelectorAll('#periods button')[i%8].click();
      await Promise.resolve();
      const s=document.querySelector('[type=range]');
      for(let i=0;i<300;i++){s.value=i%70;s.dispatchEvent(new Event('input',{bubbles:true}))}
      s.dispatchEvent(new Event('change',{bubbles:true}));
    }""")
    wait()
    assert page.locator("#holdings input[type=number]").first.input_value() == "19"
    assert page.locator("#periods .active").inner_text() == "全部"
    assert page.evaluate("labTimings.samples.at(-1).count") == 3
    assert (
        page.locator("#stats tbody tr").count() == 4
    )  # three remaining selections + benchmark
    assert "19%" in page.inner_text("#allocation")
    click("#single")
    page.select_option("#picker", "0")
    wait()
    assert page.locator("#picker option").count() == 4
    result["burst_long_ms"] = page.evaluate("longs.splice(0)")
    box = page.locator("input[type=range]").first.bounding_box()
    page.mouse.move(box["x"] + 10, box["y"] + 10)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] - 12, box["y"] + 10, steps=70)
    page.mouse.up()
    wait()
    assert float(page.locator("#holdings input[type=number]").first.input_value()) > 75
    result["drag_long_ms"] = page.evaluate("longs.splice(0)")
    result["after"] = memory()
    # A late response for a previous interval must not win a race.
    page.evaluate("""async () => {
      for (const period of ['60','36','12','1']) {
        document.querySelector('[data-period="'+period+'"]').click();
        await new Promise(resolve=>setTimeout(resolve,1));
      }
    }""")
    wait()
    assert page.evaluate("labTimings.samples.at(-1).days") < 31
    assert page.locator("#periods .active").inner_text() == "1个月"
    assert page.locator("canvas").count() == 4
    page.goto((DOCS / "lab.html").as_uri())
    wait()
    assert page.evaluate("labTimings.mode") == "主线程"
    click('[data-tool="research"]')
    click("#solve")
    page.wait_for_selector("#researchOutput:not([hidden])")
    page.goto((DOCS / "index.html").as_uri())
    page.wait_for_selector('[data-lab-drawn="1"]')
    # Touch events on a small layout, including an offline-worker fallback.
    touch = browser.new_context(
        viewport={"width": 320, "height": 780}, has_touch=True, is_mobile=True
    )
    mobile = touch.new_page()
    mobile.set_default_timeout(6000)
    mobile.on("pageerror", lambda e: errors.append(str(e)))
    mobile.goto(url + "lab.html")
    mobile.wait_for_selector("#output:not([hidden])")
    mobile.tap("#compare")
    mobile.tap("#mobileEditor")
    mobile.tap("#add")
    mobile.tap("#matches button")
    assert mobile.locator("#holdings article").count() == 4
    mobile.tap("#jump")
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    touch.close()
    page.add_init_script(
        'window.Worker=undefined;Object.defineProperty(window,"localStorage",{get(){throw Error("blocked")}})'
    )
    page.goto(url + "lab.html#share=invalid")
    wait()
    assert "失败" in page.inner_text("#saved") and "无效" in page.inner_text("#alert")
    assert not errors, errors
    print(json.dumps(result, ensure_ascii=False, indent=2))
    (OUT / "measurements.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
    context.close()


if __name__ == "__main__":
    with http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=str(DOCS))
    ) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as api:
            browser = api.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            run(browser, f"http://127.0.0.1:{server.server_port}" + PREFIX)
            browser.close()
        server.shutdown()
