#!/usr/bin/env python
"""
Ultra debug - trace through entire analog_engine flow.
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

print(f"Input shape: {price_df.shape}")

# Mimic find_best_analog_year logic
today = price_df["date"].iloc[-1]
lookback_days = 60
min_year = 1980
doy_radius = 10

print(f"Today: {today}")
print(f"Lookback: {lookback_days}")
print(f"DOY radius: {doy_radius}")

df = price_df.copy()
df = df.sort_values("date").reset_index(drop=True)

# Build ref
df["log_close"] = np.log(df["close"].astype(float))
df["ret"] = df["log_close"].diff()

idx_today = df.index[df["date"] == today]
print(f"idx_today: {idx_today.tolist()}")

if len(idx_today) == 0:
    print("ERROR: today not found!")
    exit(1)

idx_today = idx_today[0]
print(f"idx_today (int): {idx_today}")

if idx_today < lookback_days:
    print("ERROR: not enough lookback")
    exit(1)

ref_slice = df.iloc[idx_today - lookback_days + 1 : idx_today + 1]
ref_ret = ref_slice["ret"].dropna().values

print(f"ref_slice size: {len(ref_slice)}")
print(f"ref_ret size (after dropna): {len(ref_ret)}")
print(f"ref_ret[:5]: {ref_ret[:5]}")

ref_trend = ref_slice["close"].iloc[-1] - ref_slice["close"].iloc[0]
ref_trend_sign = np.sign(ref_trend)
ref_amp = ref_slice["ret"].std()

print(f"ref_trend: {ref_trend:.4f} (sign={ref_trend_sign})")
print(f"ref_amp: {ref_amp:.6f}")

today_doy = today.timetuple().tm_yday
print(f"today_doy: {today_doy}")

# Now test year loop
max_year = int(df["date"].dt.year.max())
print(f"\nTesting years {min_year}-{max_year}...")

match_count = 0
rows = []

for year in [2013, 2008, 2001, 2019, 2024]:  # Test specific years
    year_mask = df["date"].dt.year == year
    df_y = df.loc[year_mask].copy()
    
    if df_y.empty:
        print(f"  {year}: NO DATA")
        continue
    
    print(f"\n  {year}: {len(df_y)} rows")
    
    if len(df_y) <= lookback_days + 5:
        print(f"    -> NOT ENOUGH DATA (need >{lookback_days + 5})")
        continue
    
    best_score_y = None
    doy_match_count = 0
    
    for idx in range(lookback_days, min(lookback_days + 5, len(df_y))):  # Just test first few
        end_date = df_y["date"].iloc[idx]
        doy = end_date.timetuple().tm_yday
        
        doy_diff = abs(doy - today_doy)
        if doy_diff <= doy_radius:
            doy_match_count += 1
            print(f"    -> DOY match at idx={idx}, doy={doy} (diff={doy_diff})")
            
            start_idx = idx - lookback_days + 1
            seg = df_y.iloc[start_idx : idx + 1]
            seg_ret = seg["ret"].dropna().values
            
            print(f"       seg size: {len(seg)}, seg_ret size: {len(seg_ret)}, ref_ret size: {len(ref_ret)}")
            
            if len(seg_ret) == len(ref_ret):
                corr = np.corrcoef(ref_ret, seg_ret)[0, 1]
                print(f"       corr: {corr:.4f}")
                if not np.isnan(corr) and (best_score_y is None or corr > best_score_y):
                    best_score_y = corr
                    match_count += 1
            else:
                print(f"       SKIP: length mismatch")
    
    if doy_match_count == 0:
        print(f"    -> NO DOY MATCHES in first few rows")
    
    if best_score_y is not None:
        rows.append({"year": year, "best_score": best_score_y})

print(f"\nTotal matches: {match_count}")
print(f"Total rows collected: {len(rows)}")
if rows:
    print("Rows:", rows)
