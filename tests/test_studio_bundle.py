"""Test the offline bundle without opening the local market or account databases."""

import json
from pathlib import Path

from etf_lab.reports import browser, manifest, site_builder

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_interactive_bundle():
    site_builder.validate_bundle(DOCS)
    meta = json.loads((DOCS / "build-manifest.json").read_text("utf8"))
    raw = (DOCS / "data/market.js").read_text("utf8")
    data = json.loads(
        json.loads(raw.removeprefix("self.marketText=").removesuffix(";"))
    )
    assert data["version"] == meta["data_version"]
    assert data["schema"] == meta["browser_schema"]
    assert manifest.file_digest(DOCS / "data/market.js") == meta["market_sha256"]
    assert data["dates"] == sorted(set(data["dates"]))
    assert all(len(v) == len(data["dates"]) for v in data["columns"].values())
    allowed = set(browser.universe.ETF_PRESET) | {"i" + k for k in browser.BENCHMARKS}
    assert data["columns"].keys() <= allowed
    page = (DOCS / "lab.html").read_text("utf8")
    assert "plotly.min.js" not in page and ".figs.js" not in page
    assert 'src="assets/studio.js"' in page
    for asset in browser.ASSETS:
        assert (DOCS / "assets" / asset).read_text("utf8") == (
            Path(browser.__file__).with_name("assets") / asset
        ).read_text("utf8")
