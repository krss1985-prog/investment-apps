from __future__ import annotations
import pandas as _pd
import numpy as _np
from .data import get_price


def _ret(df: _pd.DataFrame, n: int):
    px = df["Adj Close"].fillna(df["Close"]).astype(float)
    if len(px) < n + 5:
        return _np.nan
    return float(px.pct_change(n).iloc[-1])


def smallcap_risk_regime(years: int = 10, refresh: bool = False):
    iwm = get_price("IWM", years=years, refresh=refresh)
    spy = get_price("SPY", years=years, refresh=refresh)

    # returns
    iwm20 = _ret(iwm, 20); iwm60 = _ret(iwm, 60)
    spy20 = _ret(spy, 20); spy60 = _ret(spy, 60)

    rel20 = iwm20 - spy20
    rel60 = iwm60 - spy60

    # simple momentum slope (60d) using linear fit on normalized prices
    px = iwm["Adj Close"].fillna(iwm["Close"]).astype(float).tail(60)
    if len(px) < 10:
        slope = 0.0
    else:
        x = _np.arange(len(px))
        y = (px / px.iloc[0]).values
        slope = _np.polyfit(x, y, 1)[0]  # >0 trend

    # Decision (brutal, but effective)
    if (rel20 > 0) and (rel60 > 0) and (slope > 0):
        label = "RISK-ON"
    elif (rel20 < 0) and (rel60 < 0) and (slope < 0):
        label = "RISK-OFF"
    else:
        label = "NEUTRAL"

    info = {
        "Regime": label,
        "IWM20%": round(iwm20*100, 2) if iwm20==iwm20 else None,
        "IWM60%": round(iwm60*100, 2) if iwm60==iwm60 else None,
        "SPY20%": round(spy20*100, 2) if spy20==spy20 else None,
        "SPY60%": round(spy60*100, 2) if spy60==spy60 else None,
        "Rel20_vs_SPY%": round(rel20*100, 2) if rel20==rel20 else None,
        "Rel60_vs_SPY%": round(rel60*100, 2) if rel60==rel60 else None,
        "TrendSlope60": float(slope),
    }
    return info
