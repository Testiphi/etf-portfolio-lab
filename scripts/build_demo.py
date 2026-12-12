"""Build a single-file showcase from a code-only allowlist. Requires only Python 3.11+."""

import hashlib
import json
import math
import random
import re
import sys
import tomllib
from datetime import date, timedelta
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/etf_lab/reports/assets"
sys.path.insert(0, str(ROOT / "src"))
from etf_lab.content import formulas

OUT = ROOT / "dist"
JS = (
    "engine",
    "portfolio",
    "workspace",
    "preferences",
    "plots",
    "print",
    "results",
    "optimizer",
    "walk",
    "research",
    "studio",
)
CODES = {
    "SIM-A": ["模拟权益 A", "权益"],
    "SIM-B": ["模拟债券 B", "债券"],
    "SIM-C": ["模拟商品 C", "商品"],
    "SIM-D": ["模拟成长 D", "权益"],
    "SIM-E": ["模拟防御 E", "权益"],
    "SIM-F": ["模拟短债 F", "债券"],
}


def synthetic():
    rng = random.Random(117)
    dates = []
    keys = [*CODES, "iSIM"]
    columns = {k: [] for k in keys}
    for day in range(2192):
        d = date(2020, 1, 1) + timedelta(days=day)
        if d.weekday() > 4:
            continue
        dates.append(str(d))
        market = rng.gauss(0, 0.011)
        for k, (beta, noise, drift) in zip(
            keys,
            [
                (1, 0.004, 0.0003),
                (-0.08, 0.002, 0.00008),
                (0.12, 0.009, 0.00015),
                (1.3, 0.008, 0.00038),
                (0.55, 0.005, 0.00024),
                (-0.01, 0.001, 0.00005),
                (0.9, 0.003, 0.00026),
            ],
            strict=True,
        ):
            xs = columns[k]
            xs.append(
                round(xs[-1] * math.exp(drift + beta * market + rng.gauss(0, noise)), 7)
                if xs
                else 1.0
            )
    params = dict(version="synthetic-117", schema=2)
    meta = dict(
        **params,
        demo=True,
        rf=0.02,
        first=dates[0],
        last=dates[-1],
        funds=CODES,
        indices={"iSIM": "模拟基准"},
        presets=[
            dict(
                key="balance",
                name="模拟均衡组合",
                weights={"SIM-A": 0.5, "SIM-B": 0.3, "SIM-C": 0.2},
            ),
            dict(
                key="defense", name="模拟防御组合", weights={"SIM-E": 0.4, "SIM-F": 0.6}
            ),
            dict(
                key="growth",
                name="模拟成长组合",
                weights={"SIM-D": 0.65, "SIM-A": 0.25, "SIM-C": 0.1},
            ),
        ],
    )
    return meta, dict(**params, dates=dates, columns=columns)


def render():
    def asset(name):
        return (ASSETS / name).read_text("utf8")

    version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"][
        "version"
    ]
    meta, prices = synthetic()
    ui = asset("studio.html")
    ui = ui[ui.index('<div id="studio">') : ui.index("<script src=")]
    ui = ui.replace("__RESEARCH__", asset("opt.html"))
    ui = formulas.studio(ui)
    ui = re.sub(r"__([A-Z]+)__", "", ui)
    ui = re.sub(r'<button data-tool="(?:chainLab|events|riskLab)">.*?</button>', "", ui)
    ui = re.sub(r'<details id="health">.*?</details>', "", ui, flags=re.S)
    ui = re.sub(
        r"<p>仅作历史研究。.*?</p>", "<p>这是模拟数据，不对应真实市场表现。</p>", ui
    )
    ui = ui.replace("添加 ETF", "添加模拟资产").replace("搜索 ETF", "搜索模拟资产")
    css = "\n".join(asset(k + ".css") for k in ("style", "studio", "opt"))
    js = "\n".join(asset(k + ".js") for k in JS)
    # Keep only the offline demo's own distribution path.
    js = js.replace("https://testiphi.github.io/etf-portfolio-lab/lab.html", "")
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>ETF Portfolio Lab · 模拟演示</title>
<style>{css}
#studio #tools{{grid-template-columns:1fr 1fr}}
.demo-head{{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding:18px 0;border-bottom:1px solid var(--line)}}
.demo-head b{{font-size:19px}}.demo-head span{{color:var(--gold)}}.demo-note{{margin-bottom:16px;color:var(--muted)}}
</style></head><body><header class="container demo-head"><b>ETF Portfolio Lab</b><span>模拟数据 · 非真实行情</span></header>
<main class="container"><p class="demo-note">试试「复制并对比」，再拖动副本的权重。六条资产路径及基准均由程序生成。</p>
<script id="meta" type="application/json">{json.dumps(meta, ensure_ascii=False)}</script>
<script id="demoPrices" type="application/json">{json.dumps(prices, separators=(",", ":"))}</script>
{ui}</main><footer class="container">v{version} · 仅供教学演示 · 模拟路径不代表历史或未来表现</footer>
<script>{js}</script></body></html>"""
    if any(
        x in html
        for x in (
            "<script src=",
            "<link ",
            "href=",
            "IF2612",
            "510300",
            "__LAB_FIGS__",
            "i000300",
            "http://",
            "https://",
        )
    ):
        raise ValueError("Unexpected resource in demo")
    return html.encode("utf8")


def build():
    OUT.mkdir(exist_ok=True)
    payload = render()
    html = OUT / "ETF-Lab-Demo.html"
    html.write_bytes(payload)
    archive = OUT / "ETF-Lab-Demo.zip"
    with ZipFile(archive, "w") as z:
        for name, body in [
            ("index.html", payload),
            ("LICENSE", (ROOT / "LICENSE").read_bytes()),
        ]:
            z.writestr(
                ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)),
                body,
                compress_type=ZIP_DEFLATED,
            )
    with ZipFile(archive) as z:
        if (
            z.namelist() != ["index.html", "LICENSE"]
            or z.read("index.html") != render()
        ):
            raise ValueError("Unexpected archive contents")
    print("Demo SHA-256", hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == "__main__":
    build()
