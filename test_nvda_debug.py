#!/usr/bin/env python
import sys
sys.path.insert(0, '.')
from cycle_app.config import AppConfig
from cycle_app.data import get_price
from cycle_app.scoring import score_ticker

cfg = AppConfig()
df = get_price("NVDA", years=1)
print("Calling score_ticker...")
result = score_ticker(df, "NVDA", cfg)
print(f"Result: astro={result.astro}, bias={result.bias}")
