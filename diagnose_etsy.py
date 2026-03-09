from cycle_app.data import get_price
from cycle_app.phase import classify_phase
import pandas as pd

# Get ETSY data via cycle_app
print('Getting ETSY data via cycle_app...')
df = get_price('ETSY', years=10, refresh=True)

print('=' * 70)
print('ETSY - DATA VIA CYCLE_APP')
print('=' * 70)
print(f'Total rows: {len(df)}')
print(f'Date range: {df["Date"].min()} to {df["Date"].max()}')
print(f'Min Close: ${df["Close"].min():.2f}')
print(f'Max Close (ATH in 10y): ${df["Close"].max():.2f}')
print(f'Latest Close: ${df["Close"].iloc[-1]:.2f}')
print()

# Find when max occurred
df['Date_dt'] = pd.to_datetime(df['Date'])
max_idx = df['Close'].idxmax()
max_date = df.loc[max_idx, 'Date']
max_price = df.loc[max_idx, 'Close']
print(f'Max Price Date: {max_date}')
print(f'Max Price: ${max_price:.2f}')
print()

# Manual DD calculation
latest = df['Close'].iloc[-1]
dd_from_max = (latest / max_price - 1.0) * 100.0
print(f'Drawdown from 10y max: {dd_from_max:.2f}%')
print()

# Classify phase with default parameters
phase_default = classify_phase(df, lookback_years=10, cycle_start_year=2020)

print('=' * 70)
print('PHASE CLASSIFICATION (lookback=10y, cycle_start=2020)')
print('=' * 70)
for k, v in phase_default.items():
    print(f'{k}: {v}')
print()

# Check data since 2020
df_2020 = df[df['Date_dt'].dt.year >= 2020]
print('=' * 70)
print('DATA SINCE 2020 (cycle_start_year)')
print('=' * 70)
print(f'Rows since 2020: {len(df_2020)}')
print(f'Min Close since 2020: ${df_2020["Close"].min():.2f}')
print(f'Max Close since 2020: ${df_2020["Close"].max():.2f}')
print(f'Latest Close: ${df_2020["Close"].iloc[-1]:.2f}')
print()

# Calculate phase position manually
range_low_2020 = df_2020['Close'].min()
range_high_10y = df['Close'].max()
latest_close = df['Close'].iloc[-1]

phase_pos_manual = (latest_close - range_low_2020) / (range_high_10y - range_low_2020)
dd_manual = (latest_close / range_high_10y - 1.0) * 100.0

print('=' * 70)
print('MANUAL CALCULATION')
print('=' * 70)
print(f'range_low (since 2020): ${range_low_2020:.2f}')
print(f'range_high (10y ATH): ${range_high_10y:.2f}')
print(f'latest_close: ${latest_close:.2f}')
print(f'phase_pos: {phase_pos_manual:.4f} ({phase_pos_manual*100:.2f}%)')
print(f'drawdown: {dd_manual:.2f}%')

if phase_pos_manual >= 0.75:
    print('Phase: ATH')
elif phase_pos_manual <= 0.25:
    print('Phase: Bottom')
else:
    print('Phase: Mid')
