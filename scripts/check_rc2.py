"""RC2 user journeys in an isolated, unprivileged browser context."""

import json
from urllib.parse import unquote


def verify_rc2(browser, origin, engine, out, capture=False):
    ctx = browser.new_context(viewport={"width": 1366, "height": 880}, locale="zh-CN")
    errors = []
    ctx.on("weberror", lambda e: errors.append(str(e.error)))
    ctx.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    ctx.set_default_timeout(10000)
    page = ctx.new_page()
    url = origin + "lab.html"

    def ready(p=page):
        p.wait_for_function("""()=>document.querySelector('#output[aria-busy=false]:not([hidden])') &&
          !document.getElementById('saved').innerText.includes('保存中')""")

    def shot(label):
        if capture and engine == "chromium":
            page.screenshot(path=out / ("rc2-" + label + ".png"))

    def rename(p, name):
        p.fill("#name", name)
        p.press("#name", "Tab")
        ready(p)

    try:
        page.goto(url)
        ready()
        page.click("#preferences summary")
        page.select_option("#defaultPolicy", "never")
        page.reload()
        ready()
        assert page.input_value("#defaultPolicy") == "never"
        stale = ctx.new_page()
        stale.goto(url)
        ready(stale)
        page.click("#create")
        assert page.input_value("#policy") == "never"
        page.fill("#search", "中证A500")
        assert "未收录" in page.inner_text("#matches")
        page.fill("#search", "nasdaq100")
        page.click("#matches button")
        ready()
        rename(page, "保留此组合")
        stale.click('[data-period="12"]')
        ready(stale)
        page.reload()
        ready()
        assert "保留此组合" in page.locator("#picker option").last.inner_text()
        # Simultaneous editing of the same original ID must preserve both versions.
        page.select_option("#picker", "0")
        rename(page, "甲的版本")
        rename(stale, "乙的版本")
        stale.close()
        page.reload()
        ready()
        names = page.locator("#picker option").all_text_contents()
        assert all(
            any(n in name for name in names)
            for n in ("甲的版本", "乙的版本", "保留此组合")
        ), names
        page.click("#files summary")
        with page.expect_download() as event:
            page.click("#backup")
        file = event.value.path()
        data = json.loads(file.read_text(encoding="utf8"))
        assert len(data["list"]) == 6 and "id" not in data["list"][0]
        page.set_input_files(
            "#file",
            {"name": "bad.json", "mimeType": "application/json", "buffer": b"{}"},
        )
        page.wait_for_function(
            "()=>document.getElementById('fileStatus').innerText.includes('无效')"
        )
        assert page.locator("#picker option").count() == 6
        page.set_input_files("#file", file)
        page.click("#appendFile")
        ready()
        assert page.locator("#picker option").count() == 12
        page.click("#undo")
        ready()
        assert page.locator("#picker option").count() == 6
        page.click('[data-period="12"]')
        page.select_option("#policy", "never")
        ready()
        page.goto(origin + "index.html")
        page.click(".clone:visible")
        ready()
        assert page.input_value("#policy") == "daily"
        assert page.inner_text("#periods .active") == "全部"
        assert "副本" in page.input_value("#name")
        page.fill("#start", "2026-12-10")
        ready()
        assert page.locator(
            "#annualNote"
        ).is_visible() and "年化收益" not in page.inner_text("#stats")
        page.fill("#end", "2026-12-09")
        assert (
            page.locator("#dateError").is_visible()
            and page.locator("#output").is_hidden()
        )
        page.click('[data-period="36"]')
        ready()
        page.click("#share")
        link = page.input_value("#url")
        cfg = json.loads(unquote(link.split("#share=")[1]))
        assert cfg["period"] == "custom" and cfg["start"] == page.input_value("#start")
        assert "副本" not in unquote(link)
        for button in ("#saveCsv", "#saveChart"):
            with page.expect_download() as event:
                page.click(button)
            content = event.value.path().read_bytes()
            if button == "#saveCsv":
                assert (
                    len(content.decode("utf-8-sig").splitlines())
                    == page.evaluate("labTimings.samples.at(-1).days") + 1
                )
            else:
                assert content.startswith(b"\x89PNG") and len(content) > 2000
        page.click('[data-tool="events"]')
        page.select_option("#kind", "基金公告")
        page.wait_for_selector("#stories article")
        assert "基金公告" in page.inner_text("#stories")
        page.select_option("#kind", "")
        page.fill("#eventSearch", "黄金")
        page.reload()
        ready()
        assert page.input_value("#eventSearch") == "黄金" and page.is_visible("#events")
        page.click('[data-tool="chainLab"]')
        page.go_back()
        page.wait_for_selector("#events:visible")
        page.go_forward()
        page.wait_for_selector("#chainLab:visible")
        page.click('[data-tool="charts"]')
        page.click('[data-period="1"]')
        ready()
        assert "累计收益" in page.inner_text("#curveTitle")
        page.locator("#graph").scroll_into_view_if_needed()
        shot("month")
        page.set_viewport_size({"width": 390, "height": 844})
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        assert page.locator("#dock").evaluate(
            "el=>el.getBoundingClientRect().bottom<=innerHeight+1"
        )
        shot("editor")
        page.click('[data-tool="research"]')
        assert page.is_disabled("#solve")
        page.click("#extend")
        ready()
        page.select_option("#goal", "parity")
        page.click("#solve")
        page.wait_for_selector("#researchOutput:not([hidden])")
        assert page.input_value("#strategy") == "parity"
        page.click("#apply")
        ready()
        page.wait_for_timeout(200)
        assert page.locator("#stats").evaluate(
            "el=>Math.abs(el.getBoundingClientRect().top)<60"
        )
        assert page.is_visible("#applied")
        shot("applied")
        page.click("#tableMode")
        assert "full-table" in page.get_attribute("#stats", "class")
        page.click("#backToStudy")
        ready()
        assert page.is_visible("#research")
        assert not errors, errors
        print(engine, "RC2 journeys passed")
    finally:
        ctx.close()
