import json
from datetime import date
from pathlib import Path
import pytest
from etf_lab.etl.chain import parse, expiry
from etf_lab.core.derivatives import bs_price


def test_settlement_roundtrip():
    snapshot = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "src/etf_lab/reports/assets/chain.json"
        ).read_text()
    )
    count = valid = 0
    errors = []
    for term in snapshot["terms"]:
        T = (
            date.fromisoformat(term["end"]) - date.fromisoformat(snapshot["date"])
        ).days / 365
        for r in term["options"]:
            count += 1
            if r["iv"] is None:
                assert "delta" not in r
                continue
            valid += 1
            price = bs_price(
                snapshot["spot"],
                r["strike"],
                T,
                snapshot["rate"],
                r["iv"],
                "call" if r["side"] == "C" else "put",
                term["q"],
            )
            errors.append(abs(price - r["settle"]))
    print("repriced contracts", valid, "max error", max(errors))
    assert valid <= count and valid > 0 and max(errors) < 1e-6
    for r in snapshot["futures"]:
        assert r["basis"] == pytest.approx(r["close"] - snapshot["spot"])


def test_date_mismatch_and_empty_chain():
    assert expiry("2610") == date(2026, 10, 16)
    with pytest.raises(ValueError, match="交易日"):
        parse(
            b"<dailydatas><dailydata><instrumentid>IF2610</instrumentid><tradingday>20260929</tradingday></dailydata></dailydatas>",
            date(2026, 9, 30),
            4300,
            0.02,
        )
    with pytest.raises(ValueError, match="缺少"):
        parse(b"<dailydatas/>", date(2026, 9, 30), 4300, 0.02)
