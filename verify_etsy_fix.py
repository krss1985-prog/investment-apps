"""
VERIFY ETSY DATA FIX
Run this to confirm ETSY shows correct data after ranking.
"""
import pandas as pd
import os

if not os.path.exists('reports/ranking.csv'):
    print("❌ No ranking.csv found!")
    print("   Go to http://localhost:8501 and click 'Run ranking'")
    exit(1)

df = pd.read_csv('reports/ranking.csv')

if 'ETSY' not in df['Ticker'].values:
    print("❌ ETSY not in ranking")
    exit(1)

etsy = df[df['Ticker'] == 'ETSY'].iloc[0]

print("=" * 70)
print("ETSY DATA VERIFICATION")
print("=" * 70)
print(f"PhaseLabel: {etsy['PhaseLabel']}")
print(f"PhasePos: {etsy['PhasePos']:.2f}")
print(f"DrawdownATH: {etsy['DrawdownATH']:.2f}%")
print(f"InvestmentScore: {etsy['InvestmentScore']:.2f}")
print(f"Rating: {etsy['InvestmentRating']}")
print()

# Verify
if etsy['PhaseLabel'] == 'Bottom':
    print("✅ CORRECT! ETSY shows Bottom phase")
    print("   Expected: Bottom (stock is down ~79% from ATH)")
elif etsy['PhaseLabel'] == 'ATH':
    print("❌ STILL WRONG! ETSY shows ATH")
    print("   This should be Bottom (stock down ~79%)")
    print()
    print("FIX:")
    print("   1. Go to http://localhost:8501")
    print("   2. Check 'Refresh price cache' checkbox (should be checked by default now)")
    print("   3. Click 'Run ranking'")
else:
    print(f"⚠️  ETSY shows {etsy['PhaseLabel']}")
    print("   Expected: Bottom")

print()
print("Expected values:")
print("  PhaseLabel: Bottom")
print("  PhasePos: ~11-12%")
print("  DrawdownATH: ~-78 to -79%")
