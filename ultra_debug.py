#!/usr/bin/env python
"""
Ultra debug with monkey-patching.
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

# Inline the logic with debug
today = price_df["date"].iloc[-1]
lookback_days = 60
min_year = 1980
doy_radius = 10

df = price_df.copy()
df = df.sort_values("date").reset_index(drop=True)
df["log_close"] = np.log(df["close"].astype(float))
df["ret"] = df["log_close"].diff()

idx_today = df[df["date"] == today].index[0]
ref_slice = df.iloc[idx_today - lookback_days + 1 : idx_today + 1]
ref_ret = ref_slice["ret"].dropna().values

print(f"ref_ret length: {len(ref_ret)}")

ref_amp = ref_slice["ret"].std()
today_doy = today.timetuple().tm_yday

rows = []
year_count = 0
doy_match_count = 0

for year in range(1999, 2025):
    year_mask = df["date"].dt.year == year
    df_y = df.loc[year_mask].copy()
    if df_y.empty:
        continue
    
    year_count += 1
    print(f"\nYear {year}: {len(df_y)} rows")
    
    if len(df_y) <= lookback_days + 5:
        print(f"  -> Too short (need > {lookback_days + 5})")
        continue
    
    df_y = df_y.reset_index(drop=True)
    df_y["doy"] = df_y["date"].dt.dayofyear
    
    for idx in range(len(df_y)):
        doy = df_y.loc[idx, "doy"]
        if abs(doy - today_doy) <= doy_radius and idx >= lookback_days:
            doy_match_count += 1
            print(f"  DOY match at idx={idx}, doy={doy}")
            
            start_idx = idx - lookback_days + 1
            seg = df_y.iloc[start_idx : idx + 1]
            seg_ret = seg["ret"].dropna().values
            
            if len(seg_ret) == len(ref_ret):
                corr = np.corrcoef(ref_ret, seg_ret)[0, 1]
                if not np.isnan(corr):
                    print(f"    corr={corr:.4f}")
                    rows.append({"year": year, "score": corr})

print(f"\nTotal years scanned: {year_count}")
print(f"Total DOY matches: {doy_match_count}")
print(f"Total rows collected: {len(rows)}")
if rows:
    print("Samples:", rows[:5])
