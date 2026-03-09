"""
Phase Engine: Classify where a ticker is in its price cycle.
For investment positioning (Bottom / Mid / ATH phases).
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def classify_phase(
    price_df: pd.DataFrame,
    lookback_years: int = 10,
    cycle_start_year: int = 2020,
) -> dict:
    """
    Klassifiser hvor aksjen er i sin pris-syklus:
      - Bottom
      - Mid
      - ATH

    price_df: kolonner ['Date', 'Close'] eller ['date', 'close'] (daily)
    
    Returns:
        dict with PhaseLabel, PhasePos, DrawdownFromATH, RangeLow, RangeHigh
    """
    if price_df.empty:
        return {
            "PhaseLabel": "Unknown",
            "PhasePos": np.nan,
            "DrawdownFromATH": np.nan,
            "RangeLow": np.nan,
            "RangeHigh": np.nan,
        }

    df = price_df.copy()
    
    # Normalize column names
    df.columns = [c.lower() for c in df.columns]
    
    if "date" not in df.columns:
        raise ValueError("price_df must contain 'date' or 'Date' column")
    
    if "close" not in df.columns:
        raise ValueError("price_df must contain 'close' or 'Close' column")

    if not np.issubdtype(df["date"].dtype, np.datetime64):
        df["date"] = pd.to_datetime(df["date"])

    df = df.sort_values("date").reset_index(drop=True)

    last_date = df["date"].iloc[-1]
    last_close = float(df["close"].iloc[-1])

    # begrens historikk til siste N år
    cutoff_year = last_date.year - lookback_years
    df_win = df[df["date"].dt.year >= cutoff_year].copy()
    if df_win.empty:
        df_win = df.copy()

    # cycle_low: after cycle_start_year
    df_cycle = df_win[df_win["date"].dt.year >= cycle_start_year].copy()
    if df_cycle.empty:
        df_cycle = df_win.copy()

    range_low = float(df_cycle["close"].min())
    range_high = float(df_win["close"].max())  # ATH i vinduet

    if range_high <= range_low:
        return {
            "PhaseLabel": "Unknown",
            "PhasePos": np.nan,
            "DrawdownFromATH": np.nan,
            "RangeLow": range_low,
            "RangeHigh": range_high,
        }

    phase_pos = (last_close - range_low) / (range_high - range_low)
    phase_pos = max(0.0, min(1.0, phase_pos))

    dd_from_ath = (last_close / range_high - 1.0) * 100.0  # i %

    # Grov fase-klassifisering
    if phase_pos <= 0.25:
        label = "Bottom"
    elif phase_pos >= 0.75:
        label = "ATH"
    else:
        label = "Mid"

    return {
        "PhaseLabel": label,
        "PhasePos": phase_pos,
        "DrawdownFromATH": dd_from_ath,
        "RangeLow": range_low,
        "RangeHigh": range_high,
    }
