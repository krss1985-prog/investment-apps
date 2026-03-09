"""
Run complete ranking with FRESH data (no cache).
This ensures all price data is current and correct.
"""
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cycle_app.core import run_complete_ranking
from cycle_app.tickers import load_tickers

print("=" * 70)
print("COMPLETE RE-RANKING WITH FRESH DATA")
print("=" * 70)
print()
print("This will:")
print("  1. Download FRESH price data for all tickers")
print("  2. Recalculate all phases, scores, and metrics")
print("  3. Generate new ranking.csv with correct data")
print()

# Load tickers
tickers = load_tickers()
print(f"Loaded {len(tickers)} tickers")
print()

# Run ranking with refresh=True to force fresh data
print("Starting ranking with FRESH data download...")
print("This may take several minutes...")
print()

try:
    df = run_complete_ranking(
        tickers=tickers,
        years=10,
        refresh=True,  # FORCE FRESH DATA
        output_path="reports/ranking.csv"
    )
    
    print()
    print("=" * 70)
    print("✅ RANKING COMPLETE!")
    print("=" * 70)
    print(f"Total stocks ranked: {len(df)}")
    print(f"Output: reports/ranking.csv")
    print()
    
    # Verify ETSY
    if 'ETSY' in df['Ticker'].values:
        etsy = df[df['Ticker'] == 'ETSY'].iloc[0]
        print("ETSY Verification:")
        print(f"  Phase: {etsy['PhaseLabel']}")
        print(f"  PhasePos: {etsy['PhasePos']:.2f}")
        print(f"  DrawdownATH: {etsy['DrawdownATH']:.2f}%")
        print()
        
        if etsy['PhaseLabel'] == 'ATH':
            print("⚠️  WARNING: ETSY still showing ATH - data issue persists!")
        else:
            print("✅ ETSY data looks correct!")
    
except Exception as e:
    print(f"❌ Error during ranking: {e}")
    import traceback
    traceback.print_exc()
