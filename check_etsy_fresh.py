import yfinance as yf
import pandas as pd
from cycle_app.phase import classify_phase

# Download fresh ETSY data
print('Downloading fresh ETSY data from Yahoo Finance...')
etsy = yf.Ticker('ETSY')
df = etsy.history(period='10y')

print('=' * 60)
print('ETSY - FRESH DATA FROM YAHOO FINANCE')
print('=' * 60)
print(f'Total rows: {len(df)}')
print(f'Date range: {df.index.min()} to {df.index.max()}')
print(f'Min Close: ${df["Close"].min():.2f}')
print(f'Max Close (ATH): ${df["Close"].max():.2f}')
print(f'Latest Close: ${df["Close"].iloc[-1]:.2f}')
print()

# Find when ATH occurred
ath_date = df['Close'].idxmax()
ath_price = df['Close'].max()
print(f'ATH Date: {ath_date}')
print(f'ATH Price: ${ath_price:.2f}')
print()

# Manual DD calculation
latest = df['Close'].iloc[-1]
dd = (latest / ath_price - 1.0) * 100.0
print(f'Manual Drawdown: {dd:.2f}%')
print()

# Convert to format for classify_phase
df_for_phase = df.reset_index()
df_for_phase.columns = ['Date'] + df_for_phase.columns.tolist()[1:]
df_for_phase['Date'] = pd.to_datetime(df_for_phase['Date'])

# Classify phase
phase = classify_phase(df_for_phase, lookback_years=10, cycle_start_year=2020)

print('=' * 60)
print('PHASE CLASSIFICATION')
print('=' * 60)
for k, v in phase.items():
    print(f'{k}: {v}')
print()

# Check 2020-onwards
df_2020 = df[df.index.year >= 2020]
print(f'Since 2020:')
print(f'  Min: ${df_2020["Close"].min():.2f}')
print(f'  Max: ${df_2020["Close"].max():.2f}')
print(f'  Latest: ${df_2020["Close"].iloc[-1]:.2f}')
