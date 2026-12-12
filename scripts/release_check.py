"""Offline release gates for a source checkout and its public GitHub Pages bundle."""

from pathlib import Path
import json
import re
import subprocess
import tomllib
from html.parser import HTMLParser
from urllib.parse import urlsplit
from etf_lab import __version__, universe
from etf_lab.reports import browser, manifest, site_builder

ROOT = Path(__file__).resolve().parents[1]


def require(value, check):
    if not value:
        raise ValueError(check)


class Resources(HTMLParser):
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for attr in ("src", "href", "data-src"):
            if attr not in a:
                continue
            url = urlsplit(a[attr])
            if (
                tag == "a"
                and url.scheme in ("https", "http")
                and url.hostname
                and not url.username
            ):
                continue
            require(
                not url.scheme
                and not url.netloc
                and not url.path.startswith(("/", "\\")),
                f"non-portable {tag} {attr}",
            )


def check(root=ROOT):
    docs = root / "docs"
    site_builder.validate_bundle(docs.resolve())
    metadata = json.loads((docs / "build-manifest.json").read_text("utf8"))
    require(
        tomllib.loads((root / "pyproject.toml").read_text("utf8"))["project"]["version"]
        == metadata["code_version"]
        == __version__,
        "version mismatch",
    )
    require(
        metadata["source_sha256"] == manifest.source_digest(root / "src/etf_lab"),
        "build source is stale",
    )
    require(
        metadata["requirements_lock_sha256"]
        == manifest.file_digest(root / "requirements.lock"),
        "lock mismatch",
    )
    expected = {
        "index.html",
        "lab.html",
        "about.html",
        "concepts.html",
        ".nojekyll",
        "assets/lab.js",
        "assets/style.css",
        "assets/plotly.min.js",
        "data/market.js",
        "data/preset_prices.json",
    }
    expected.update("assets/" + name for name in browser.ASSETS)
    for preset in metadata["reports"]:
        expected.update([preset["key"] + ".html", "data/" + preset["key"] + ".figs.js"])
    files = {p.relative_to(docs).as_posix() for p in docs.rglob("*") if p.is_file()}
    require(
        files == expected | {"build-manifest.json"},
        "unexpected or missing public files",
    )
    require(expected == set(metadata["artifacts"]), "incomplete digest inventory")
    for rel in files:
        path = docs / rel
        require(
            not path.is_symlink() and path.resolve().is_relative_to(docs.resolve()),
            "unsafe public path",
        )
        if rel != "build-manifest.json":
            require(
                manifest.text_digest(path) == metadata["artifacts"][rel],
                f"changed artifact: {rel}",
            )
        if path.suffix == ".html":
            parser = Resources()
            parser.feed(path.read_text("utf8"))
        if rel != "assets/plotly.min.js":
            require(
                not re.search(
                    rb"(?i)private_analysis|storage-user-|\.storage_secret|[a-z]:[\\/]+users[\\/]|\.duckdb|portfolio\.db|-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}",
                    path.read_bytes(),
                ),
                f"private marker: {rel}",
            )
    raw = (docs / "data/market.js").read_text("utf8")
    market = json.loads(
        json.loads(raw.removeprefix("self.marketText=").removesuffix(";"))
    )
    require(
        set(market["columns"])
        == set(universe.ETF_PRESET) | {"i" + k for k in browser.BENCHMARKS},
        "unexpected public symbols",
    )
    require(market["version"] == metadata["data_version"], "market version mismatch")
    dates = metadata["research"]["dates"]
    require(
        dates["prices"] == market["dates"][-1]
        and all(d <= dates["prices"] for d in dates.values()),
        "invalid snapshot dates",
    )
    require(
        all(
            dates[k] == dates["prices"]
            for k in ("chain", "fx_rate", "factors", "bond_yield")
        ),
        "unsynchronized research data",
    )
    return len(files)


def check_tracking():
    files = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    banned = re.compile(
        r"(^data/|^\.nicegui/|^\.venv/|^pytest-of-|(^|/)\.env($|\.)|\.(db|duckdb|sqlite|pem|p12|log)$)",
        re.I,
    )
    require(not any(banned.search(f) for f in files), "private file tracked")


if __name__ == "__main__":
    print("Validated public artifacts:", check())
    check_tracking()
    print("Tracked paths passed")
