#!/usr/bin/env python
"""
Test Analog Engine v1 on real tickers.
Shows: ActiveAnalogYear, AnalogTopYears, AnalogQuality, AnalogScore
"""

import sys
from datetime import datetime
import pandas as pd
from cycle_app.config import AppConfig
from cycle_app.data import get_price
from cycle_app.scoring import score_ticker

def test_analog_on_ticker(ticker: str, cfg) -> None:
    """Score a ticker and display analog results."""
    print(f"\n{'='*70}")
    print(f"Testing Analog Engine v1 on: {ticker}")
    print(f"{'='*70}")
    
    try:
        # Fetch price data
        df = get_price(ticker, years=cfg.years)
        if df is None or len(df) == 0:
            print(f"ERROR: Could not fetch data for {ticker}")
            return
        
        print(f"[OK] Loaded {len(df)} rows of data (from {df['Date'].min().date()} to {df['Date'].max().date()})")
        
        # Score
        score = score_ticker(df, ticker, cfg)
        
        # Display analog fields
        print(f"\n  Ticker:                 {score.ticker}")
        print(f"  Active Analog Year:     {score.active_analog_year}")
        print(f"  Top Years:              {score.analog_years}")
        print(f"  Analog Quality:         {score.analog_quality}")
        print(f"  Analog Score (0-100):   {score.analog:.2f}")
        print(f"  Analog Window:          {score.analog_window}")
        
        print(f"\n  Full Score Summary:")
        print(f"    Total:   {score.total:.2f}")
        print(f"    MTF:     {score.mtf:.2f}")
        print(f"    Analog:  {score.analog:.2f}")
        print(f"    Astro:   {score.astro:.2f}")
        print(f"    Struct:  {score.structure:.2f}")
        print(f"    Cycle:   {score.cycle_len} days")
        print(f"    Next Turn: {score.next_turn}")
        print(f"    Bias:    {score.bias}")
        
    except Exception as e:
        print(f"ERROR scoring {ticker}: {e}")
        import traceback
        traceback.print_exc()

def main():
    cfg = AppConfig()
    
    # Test on a few tickers to see if analog_engine v1 picks different years
    test_tickers = ["NVDA", "MSFT", "TSLA", "SPY", "GLD"]
    
    for ticker in test_tickers:
        try:
            test_analog_on_ticker(ticker, cfg)
        except KeyboardInterrupt:
            print("\n[INTERRUPTED]")
            sys.exit(0)
        except Exception as e:
            print(f"Failed on {ticker}: {e}")
            continue
    
    print(f"\n{'='*70}")
    print("Analog Engine v1 test completed")
    print(f"{'='*70}\n")

if __name__ == "__main__":
    main()
