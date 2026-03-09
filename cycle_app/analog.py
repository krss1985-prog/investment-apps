from __future__ import annotations
import numpy as np
import pandas as _pd

def _norm_path(series: _pd.Series) -> np.ndarray:
    s = series.astype(float).values
    if len(s) < 5:
        return np.array([])
    base = s[0]
    if base == 0 or np.isnan(base):
        return np.array([])
    return (s / base) - 1.0

def best_year_analogs(df: _pd.DataFrame, lookback_days: int = 180, top_n: int = 5):
    dfx = df.copy()
    dfx = dfx.dropna(subset=["Date", "Close"]).copy()
    dfx["Px"] = dfx["Adj Close"].fillna(dfx["Close"]).astype(float)
    dfx["Year"] = dfx["Date"].dt.year
    dfx["Doy"] = dfx["Date"].dt.dayofyear

    tail = dfx.tail(lookback_days)
    target = _norm_path(tail["Px"])
    if len(target) == 0:
        return []

    last_doy = int(tail["Doy"].iloc[-1])
    window = len(target)

    scores = []
    years = sorted(dfx["Year"].unique())
    curr_year = int(tail["Year"].iloc[-1])

    for y in years:
        if y == curr_year:
            continue
        seg = dfx[dfx["Year"] == y].sort_values("Date")

        # take the same DOY window ending near last_doy
        seg_end = seg[seg["Doy"] <= last_doy].tail(window)
        if len(seg_end) < int(window * 0.85):
            continue

        cand = _norm_path(seg_end["Px"])
        if len(cand) != len(target):
            continue

        dist = float(np.sqrt(np.mean((cand - target) ** 2)))
        scores.append((y, dist))

    scores.sort(key=lambda t: t[1])
    return scores[:top_n]

def forward_composite(df: _pd.DataFrame, analog_years: list[int], lookback_days: int = 180, forward_days: int = 60):
    """Build forward composite path from analog years. Returns median and quantiles."""
    dfx = df.dropna(subset=["Date","Adj Close","Close"]).copy()
    dfx["Px"] = dfx["Adj Close"].fillna(dfx["Close"]).astype(float)
    dfx["Year"] = dfx["Date"].dt.year
    dfx["Doy"] = dfx["Date"].dt.dayofyear

    tail = dfx.tail(lookback_days)
    last_doy = int(tail["Doy"].iloc[-1])
    paths = []
    for y in analog_years:
        seg = dfx[dfx["Year"] == y].sort_values("Date")
        hist = seg[seg["Doy"] <= last_doy].tail(lookback_days)
        fwd = seg[seg["Doy"] > last_doy].head(forward_days)
        if len(hist) < lookback_days * 0.9 or len(fwd) < forward_days * 0.6:
            continue
        base = float(hist["Px"].iloc[0])
        # create combined normalized path (hist then forward)
        comb = _pd.concat([hist["Px"], fwd["Px"]], ignore_index=True).astype(float).values
        comb = (comb / base) - 1.0
        paths.append(comb)
    if not paths:
        return None
    # align lengths
    L = min(len(p) for p in paths)
    X = np.vstack([p[:L] for p in paths])
    med = np.median(X, axis=0)
    q25 = np.quantile(X, 0.25, axis=0)
    q75 = np.quantile(X, 0.75, axis=0)
    return {"median": med, "q25": q25, "q75": q75, "len": L}
