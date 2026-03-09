#!/usr/bin/env python
"""
Check first few rows of 2013.
"""

import pandas as pd
from cycle_app.data import get_price

ticker = "NVDA"
df = get_price(ticker, years=25)

df_clean = df.dropna(subset=["Date", "Adj Close", "Close"]).copy()
df_clean["date"] = pd.to_datetime(df_clean["Date"]).dt.normalize()
df_clean["close"] = df_clean["Adj Close"].fillna(df_clean["Close"]).astype(float)
price_df = df_clean[["date", "close"]].copy()

df = price_df.copy()
df = df.sort_values("date").reset_index(drop=True)

df_2013 = df[df["date"].dt.year == 2013].copy()
df_2013["doy"] = df_2013["date"].dt.dayofyear

print("First 10 rows of 2013:")
print(df_2013[["date", "doy"]].head(10).to_string())

lookback_days = 60
print(f"\n With lookback_days={lookback_days}:")
print(f"First {lookback_days} rows NOT eligible (need at least {lookback_days} rows before)")
print(f"Starting from index {lookback_days} (row #{lookback_days}):")
print(df_2013[["date", "doy"]].iloc[lookback_days:lookback_days+10].to_string())

today_doy = 13
doy_radius = 10
for idx in range(lookback_days, min(lookback_days + 10, len(df_2013))):
    doy = df_2013.iloc[idx]["doy"]
    doy_diff = abs(doy - today_doy)
    matches = "MATCH" if doy_diff <= doy_radius else "no match"
    print(f"idx={idx}: doy={doy}, diff={doy_diff} {matches}")
