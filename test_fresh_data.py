"""
Quick ranking test with fresh data to verify ETSY fix.
"""
import sys
import os
sys.path.insert(0, '.')

from cycle_app.data import get_price
from cycle_app.scoring import score_ticker
from cycle_app.config import AppConfig
from cycle_app.phase import classify_phase
import pandas as pd

# Test tickers including ETSY
test_tickers = ['NVDA', 'AAPL', 'MSFT', 'ETSY', 'META']

cfg = AppConfig()
cfg.years = 10

print("=" * 70)
print("QUICK RANKING TEST WITH FRESH DATA")
print("=" * 70)
print()

results = []

for ticker in test_tickers:
    print(f"Processing {ticker}...", flush=True)
    try:
        # Get FRESH data (refresh=True)
        df = get_price(ticker, years=10, refresh=True)
        
        if df.empty:
            print(f"  ❌ No data")
            continue
        
        # Classify phase
        phase_info = classify_phase(df, lookback_years=10, cycle_start_year=2020)
        
        # Get basic info
        latest_price = df['Close'].iloc[-1]
        ath_price = df['Close'].max()
        
        results.append({
            'Ticker': ticker,
            'Latest': f'${latest_price:.2f}',
            'ATH': f'${ath_price:.2f}',
            'PhaseLabel': phase_info['PhaseLabel'],
            'PhasePos': f'{phase_info["PhasePos"]*100:.1f}%',
            'DrawdownATH': f'{phase_info["DrawdownFromATH"]:.1f}%'
        })
        
        print(f"  ✅ {phase_info['PhaseLabel']} ({phase_info['PhasePos']*100:.1f}%) - DD: {phase_info['DrawdownFromATH']:.1f}%")
        
    except Exception as e:
        print(f"  ❌ Error: {e}")
        continue

print()
print("=" * 70)
print("RESULTS")
print("=" * 70)

df_results = pd.DataFrame(results)
print(df_results.to_string(index=False))
print()

# Check ETSY specifically
if 'ETSY' in df_results['Ticker'].values:
    etsy_row = df_results[df_results['Ticker'] == 'ETSY'].iloc[0]
    print("=" * 70)
    print("ETSY VERIFICATION:")
    print("=" * 70)
    print(f"Phase: {etsy_row['PhaseLabel']}")
    print(f"Position: {etsy_row['PhasePos']}")
    print(f"Drawdown: {etsy_row['DrawdownATH']}")
    print()
    
    if 'Bottom' in str(etsy_row['PhaseLabel']):
        print("✅ ETSY IS CORRECT - Shows Bottom phase!")
    else:
        print(f"⚠️  ETSY shows {etsy_row['PhaseLabel']} - may still be wrong")
