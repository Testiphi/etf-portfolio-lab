"""Release-candidate boundaries exercised without the private warehouse."""

from pathlib import Path
from zipfile import ZipFile
import importlib.util
import json
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]


def demo_module():
    spec = importlib.util.spec_from_file_location(
        "build_demo", ROOT / "scripts/build_demo.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_showcase_contains_only_generated_series(tmp_path):
    mod = demo_module()
    mod.OUT = tmp_path
    mod.build()
    with ZipFile(tmp_path / "ETF-Lab-Demo.zip") as z:
        assert z.namelist() == ["index.html", "LICENSE"]
        assert z.read("LICENSE") == (ROOT / "LICENSE").read_bytes()
        body = z.read("index.html").decode()
    assert "非真实行情" in body and "default-src 'none'" in body
    assert not any(
        s in body
        for s in [
            "https://",
            "http://",
            "<script src=",
            'src="assets/',
            "i000300",
            "510300",
            "private_analysis",
            "<link ",
        ]
    )

    def payload(id):
        return json.loads(
            re.search(
                f'<script id="{id}" type="application/json">(.*?)</script>', body
            )[1]
        )

    assert payload("meta")["demo"] is True
    data = payload("demoPrices")
    assert set(data["columns"]) == set(mod.CODES) | {"iSIM"}
    assert all(
        len(v) == len(data["dates"]) and min(v) > 0 for v in data["columns"].values()
    )
    assert body.encode() == mod.render()


def test_showcase_ignores_unlisted_data(tmp_path):
    mod = demo_module()
    prev = mod.render()
    mod.ASSETS = tmp_path
    source = ROOT / "src/etf_lab/reports/assets"
    for name in (
        "studio.html",
        "opt.html",
        "style.css",
        "studio.css",
        "opt.css",
        *(k + ".js" for k in mod.JS),
    ):
        shutil.copyfile(source / name, tmp_path / name)
    (tmp_path / "chain.json").write_text("NEVER INCLUDE THIS")
    assert prev == mod.render()


def test_plotly_license_ships_with_report():
    page = (ROOT / "docs/index.html").read_text("utf8")
    assert 'href="assets/plotly.LICENSE.txt"' in page
    text = (ROOT / "docs/assets/plotly.LICENSE.txt").read_text("utf8")
    assert "MIT License" in text and "Plotly" in text
