from cycle_app.data import get_price
from cycle_app.phase import classify_phase

# Get ETSY data
df = get_price('ETSY', years=10)

print('=' * 60)
print('ETSY DATA ANALYSIS')
print('=' * 60)
print(f'Total rows: {len(df)}')
print(f'Date range: {df["Date"].min()} to {df["Date"].max()}')
print(f'Min Close: ${df["Close"].min():.2f}')
print(f'Max Close: ${df["Close"].max():.2f}')
print(f'Latest Close: ${df["Close"].iloc[-1]:.2f}')
print()

# Check for ATH around 2021
df_2021 = df[df["Date"].dt.year == 2021]
if not df_2021.empty:
    print(f'2021 Max: ${df_2021["Close"].max():.2f}')
print()

# Classify phase
phase = classify_phase(df)

print('=' * 60)
print('PHASE CLASSIFICATION')
print('=' * 60)
for k, v in phase.items():
    print(f'{k}: {v}')
print()

# Manual calculation
latest = df["Close"].iloc[-1]
ath = df["Close"].max()
dd = (latest / ath - 1.0) * 100.0

print('=' * 60)
print('MANUAL ATH CALCULATION')
print('=' * 60)
print(f'Latest price: ${latest:.2f}')
print(f'ATH (all-time): ${ath:.2f}')
print(f'Drawdown: {dd:.2f}%')
print()

# Check recent data
print('Last 10 days:')
print(df[['Date', 'Close']].tail(10))
