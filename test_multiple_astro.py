#!/usr/bin/env python
import sys
sys.path.insert(0, '.')
from cycle_app.config import AppConfig
from cycle_app.data import get_price
from cycle_app.scoring import score_ticker

cfg = AppConfig()
tickers = ["NVDA", "TSLA", "MSFT"]

print("Testing astro scaling across multiple tickers:")
print("-" * 70)
print(f"{'Ticker':<6} {'Astro':<10} {'RawScore':<10} {'Bias':<8} {'Total':<7}")
print("-" * 70)
for ticker in tickers:
    try:
        df = get_price(ticker, years=2)
        result = score_ticker(df, ticker, cfg)
        print(f"{ticker:<6} {result.astro:<10.2f} {'?':<10} {result.bias:<8} {result.total:<7.2f}")
    except Exception as e:
        print(f"{ticker:<6} ERROR: {e}")
print("-" * 70)
print("Expected with scale=3.0:")
print("  raw_astro=16.06 → scaled=48.18 (JPM example)")
print("  raw_astro=21.41 → scaled=64.23 (NVDA example)")
print("  raw_astro=0.0005 → scaled=0.00 (very small)")

