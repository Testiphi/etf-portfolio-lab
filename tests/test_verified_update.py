from datetime import date
import hashlib
import json

import pandas as pd
import pytest
from etf_lab.etl.verified import Batch, match, rebase


def series(values):
    return pd.Series(
        values,
        index=pd.to_datetime(
            ["2020-08-21", "2026-09-30", "2026-10-15", "2026-10-16"][: len(values)]
        ),
    )


def test_cash_dividend_requires_complete_independent_adjustment():
    old = pd.DataFrame(
        {"close": series([1.141, 1.417]), "close_adj": series([0.809, 1.417])}
    )
    raw = series([1.142, 1.417, 1.430, 1.36])
    adj = series([0.749, 1.356, 1.369, 1.36])
    day = date(2026, 10, 16)
    proof = rebase("515180", old, raw, adj, day)
    assert proof["checked_days"] == 2 and proof["raw_differences"] == 1
    for changed in (adj + 0.001, adj.where(adj.index != adj.index[-1], 1.299)):
        with pytest.raises(ValueError):
            rebase("515180", old, raw, changed, day)
    with pytest.raises(ValueError):
        rebase("515180", old, raw.iloc[1:], adj.iloc[1:], day)
    with pytest.raises(ValueError):
        rebase("510300", old, raw, adj, day)


def test_missing_or_conflicting_days_block_batch():
    s = series([1.0, 2.0, 3.0])
    for bad in (s.iloc[:-1], s * 1.002, pd.concat([s, s]), s * 0):
        with pytest.raises(ValueError):
            match(s, bad, s.index, "test")
    assert match(s, s, s.index, "test")["overlap"] == 3


def test_batch_offline_cache_requires_intact_metadata(tmp_path):
    b = Batch(tmp_path, date(2026, 10, 16), True)
    csv = "date,close\n2026-10-16,1.23\n"
    content = dict(
        key="a",
        csv=csv,
        source="sohu",
        through="2026-10-16",
        sha256=hashlib.sha256(csv.encode()).hexdigest(),
    )
    path = tmp_path / "a.json"
    path.write_text(json.dumps(content))
    assert b.cached("a", None)[1].close.iloc[-1] == 1.23
    path.write_text(json.dumps(dict(content, csv=csv + " ")))
    with pytest.raises(ValueError):
        b.cached("a", None)
    with pytest.raises(ValueError):
        b.cached("missing", None)
