#!/usr/bin/env python
import sys
sys.path.insert(0, '.')
from cycle_app.config import AppConfig
from cycle_app.data import get_price
from cycle_app.scoring import score_ticker

cfg = AppConfig()
print("Testing score_ticker for NVDA...")
try:
    df = get_price("NVDA", years=3)
    print(f"[OK] Got {len(df)} rows of data")
    result = score_ticker(df, "NVDA", cfg)
    print(f"[OK] score_ticker returned")
    print(f"[RESULT] astro={result.astro:.2f}, bias={result.bias}")
except Exception as e:
    print(f"[FAIL] Error: {e}")
    import traceback
    traceback.print_exc()
