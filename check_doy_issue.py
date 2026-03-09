#!/usr/bin/env python
"""
Check what's happening with DOY 13 in a year.
"""

import pandas as pd
import numpy as np
from cycle_app.data import get_price

ticker = "NVDA"
df = get_price(ticker, years=25)

df_clean = df.dropna(subset=["Date", "Adj Close", "Close"]).copy()
df_clean["date"] = pd.to_datetime(df_clean["Date"]).dt.normalize()
df_clean["close"] = df_clean["Adj Close"].fillna(df_clean["Close"]).astype(float)
price_df = df_clean[["date", "close"]].copy()

df = price_df.copy()
df = df.sort_values("date").reset_index(drop=True)

df_y = df[df["date"].dt.year == 2013].copy()
df_y = df_y.reset_index(drop=True)
df_y["doy"] = df_y["date"].dt.dayofyear

print("2013 data:")
print(f"  Rows: {len(df_y)}")
print(f"  Date range: {df_y['date'].min()} to {df_y['date'].max()}")

today_doy = 13
print(f"\nSearching for DOY {today_doy}...")
for idx in range(len(df_y)):
    doy = df_y.loc[idx, "doy"]
    if abs(doy - today_doy) <= 10:
        print(f"  idx={idx}, date={df_y.loc[idx, 'date']}, doy={doy}")

lookback_days = 60
print(f"\nNow requiring idx >= {lookback_days}:")
for idx in range(lookback_days, len(df_y)):
    doy = df_y.loc[idx, "doy"]
    if abs(doy - today_doy) <= 10:
        print(f"  idx={idx}, date={df_y.loc[idx, 'date']}, doy={doy}")
print("(none found, because by then we're already into April/May)")
