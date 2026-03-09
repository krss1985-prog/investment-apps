#!/usr/bin/env python
"""
Check what DOY values exist in the 2013 year.
"""

import pandas as pd
import numpy as np
from cycle_app.data import get_price

ticker = "NVDA"
df = get_price(ticker, years=25)

# Prepare price_df
df_clean = df.dropna(subset=["Date", "Adj Close", "Close"]).copy()
df_clean["date"] = pd.to_datetime(df_clean["Date"]).dt.normalize()
df_clean["close"] = df_clean["Adj Close"].fillna(df_clean["Close"]).astype(float)
price_df = df_clean[["date", "close"]].copy()

df = price_df.copy()
df = df.sort_values("date").reset_index(drop=True)

# Check 2013
df_2013 = df[df["date"].dt.year == 2013].copy()
print(f"2013 data points: {len(df_2013)}")
print(f"2013 date range: {df_2013['date'].min()} to {df_2013['date'].max()}")

df_2013["doy"] = df_2013["date"].dt.dayofyear
print(f"2013 DOY range: {df_2013['doy'].min()} to {df_2013['doy'].max()}")

# Count by DOY
doy_counts = df_2013.groupby("doy").size()
print(f"\n2013 DOY distribution:")
print(f"  DOYs with data: {sorted(doy_counts.index.tolist())[:20]}")

# Today is DOY 13
today_doy = 13
doy_radius = 10
target_range = (today_doy - doy_radius, today_doy + doy_radius)
print(f"\nTarget DOY range: {target_range}")
doys_in_range = df_2013[(df_2013["doy"] >= target_range[0]) | (df_2013["doy"] <= target_range[1])]
print(f"Rows in 2013 matching DOY range: {len(doys_in_range)}")
if len(doys_in_range) > 0:
    print(f"DOYs found: {sorted(doys_in_range['doy'].unique().tolist())}")
