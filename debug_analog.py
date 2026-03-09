#!/usr/bin/env python
"""
Debug find_best_analog_year engine directly.
"""

import pandas as pd
import numpy as np
from cycle_app.data import get_price
from cycle_app.analog_engine import find_best_analog_year

ticker = "NVDA"
df = get_price(ticker, years=25)

# Prepare price_df
df_clean = df.dropna(subset=["Date", "Adj Close", "Close"]).copy()
df_clean["date"] = pd.to_datetime(df_clean["Date"]).dt.normalize()
df_clean["close"] = df_clean["Adj Close"].fillna(df_clean["Close"]).astype(float)
price_df = df_clean[["date", "close"]].copy()

print(f"Price data shape: {price_df.shape}")
print(f"Date range: {price_df['date'].min()} to {price_df['date'].max()}")
print(f"Close price range: {price_df['close'].min():.2f} to {price_df['close'].max():.2f}")

# Test with different lookback_days
for lookback in [40, 60, 80]:
    print(f"\n{'='*70}")
    print(f"Testing with lookback_days={lookback}")
    print(f"{'='*70}")
    
    result = find_best_analog_year(
        price_df=price_df,
        today=price_df["date"].max(),
        lookback_days=lookback,
        min_year=1980,
        doy_radius=10,
    )
    
    print(f"Active year: {result['active_year']}")
    print(f"Top years: {result['top_years']}")
    
    scores_df = result['scores']
    if scores_df is not None and not scores_df.empty:
        print(f"\nTop 5 scores:")
        print(scores_df.head()[["year", "best_score", "best_corr", "amp_ratio", "trend_match"]].to_string())
    else:
        print("No scores found!")
