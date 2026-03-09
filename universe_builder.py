import pandas as pd
import yfinance as yf
from pathlib import Path

# Example: Build SPX + NDX universe with sector/subsector
# You can expand this logic as needed

def fetch_spx_ndx_tickers():
    # For demo: use static lists, or fetch from Wikipedia/yfinance
    spx = yf.Tickers(' '.join([
        'AAPL','MSFT','GOOGL','AMZN','NVDA','META','TSLA','BRK-B','UNH','JPM','V','MA','AVGO','HD','PG','LLY','ADBE','COST','CRM','PEP','MRK'
    ]))
    ndx = yf.Tickers(' '.join([
        'AAPL','MSFT','GOOGL','AMZN','NVDA','META','TSLA','ADBE','AVGO','PEP','COST','CSCO','TMUS','TXN','QCOM','INTC','AMGN','SBUX','MDLZ','ISRG','GILD'
    ]))
    tickers = set(spx.tickers.keys()) | set(ndx.tickers.keys())
    return list(tickers)

def build_universe():
    tickers = fetch_spx_ndx_tickers()
    rows = []
    for t in tickers:
        try:
            info = yf.Ticker(t).info
            rows.append({
                'ticker': t,
                'name': info.get('shortName', ''),
                'sector': info.get('sector', ''),
                'subsector': info.get('industry', ''),
                'region': info.get('country', ''),
            })
        except Exception:
            rows.append({'ticker': t, 'name': '', 'sector': '', 'subsector': '', 'region': ''})
    df = pd.DataFrame(rows)
    df.to_csv('taxonomy_auto.csv', index=False)
    print(f"taxonomy_auto.csv written with {len(df)} tickers.")

if __name__ == "__main__":
    build_universe()
