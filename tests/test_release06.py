import numpy as np
import pandas as pd
from etf_lab.etl.factors import align, attribution


def test_fx_and_market_lag():
    days = pd.date_range("2020-01-01", periods=100)
    us = pd.DataFrame(dict(observed=days, index=np.exp(np.sin(np.arange(100)) * 0.01)))
    local = pd.DataFrame(dict(date=days, fx=np.exp(np.cos(np.arange(100)) * 0.01)))
    frame = align(local, us)
    assert (frame.observed < frame.date).all()
    frame["etf"] = frame["index"] * frame.fx
    p = attribution(frame)
    assert abs(p["residual"]) < 1e-12 and abs(p["r2"] - 1) < 1e-12
    np.testing.assert_allclose(p["beta"], [1, 1], atol=1e-10)
