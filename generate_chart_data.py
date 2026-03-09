"""
Quick data generator for investment dashboard charts.
Generates dummy price and astro data for testing visualization.
"""
import yfinance as yf
import pandas as pd
import numpy as np
import os


def generate_prices(tickers: list[str], start_date: str = "2010-01-01"):
    """Generate prices_daily.parquet from yfinance."""
    print("=" * 60)
    print("STEP 1: Generating Price Data")
    print("=" * 60)
    print(f"Fetching data for {len(tickers)} tickers from {start_date}...")
    print()
    
    frames = []
    
    for i, t in enumerate(tickers, 1):
        print(f"[{i}/{len(tickers)}] Fetching {t}...", end=" ", flush=True)
        try:
            df = yf.download(t, start=start_date, progress=False, show_errors=False)
            if df.empty:
                print("❌ No data")
                continue
                
            df = df[["Close"]].reset_index()
            df["Ticker"] = t
            df.rename(columns={"Close": "close", "Date": "date"}, inplace=True)
            df["date"] = pd.to_datetime(df["date"]).dt.normalize()
            frames.append(df[["date", "Ticker", "close"]])
            print(f"✅ {len(df)} days")
        except KeyboardInterrupt:
            print("\n⚠️ Interrupted by user")
            break
        except Exception as e:
            print(f"❌ Error: {str(e)[:50]}")
    
    if not frames:
        print("No price data collected!")
        return
    
    prices = pd.concat(frames, ignore_index=True)
    os.makedirs("data", exist_ok=True)
    prices.to_parquet("data/prices_daily.parquet", index=False)
    print()
    print(f"✅ Saved {len(prices)} price rows to data/prices_daily.parquet")
    print()


def generate_astro_dummy(tickers: list[str], start_date: str = "2020-01-01", end_date: str = "2024-12-31"):
    """Generate dummy astro_events.parquet for testing."""
    print("=" * 60)
    print("STEP 2: Generating Astro Events (Dummy Data)")
    print("=" * 60)
    print(f"Generating astro events for {len(tickers)} tickers...")
    print()
    
    dates = pd.date_range(start_date, end_date, freq="D")
    frames = []
    
    for i, t in enumerate(tickers, 1):
        print(f"[{i}/{len(tickers)}] Generating astro for {t}...", end=" ")
        
        rows = []
        for d in dates:
            # Simple sine wave pattern for demo (replace with real astro later)
            astro_val = np.sin(len(t) * d.toordinal() * 0.0005)
            
            # Classify bias
            if astro_val > 0.2:
                bias = "bull"
            elif astro_val < -0.2:
                bias = "bear"
            else:
                bias = "neutral"
            
            rows.append({
                "ticker": t,
                "date": d,
                "bull_score": max(0, astro_val * 100),
                "bear_score": max(0, -astro_val * 100),
                "astro_score": astro_val * 100,
                "astro_bias": bias,
            })
        
        frames.append(pd.DataFrame(rows))
        print(f"✅ {len(rows)} events")
    
    astro = pd.concat(frames, ignore_index=True)
    os.makedirs("data", exist_ok=True)
    astro.to_parquet("data/astro_events.parquet", index=False)
    print()
    print(f"✅ Saved {len(astro)} astro event rows to data/astro_events.parquet")
    print()


def main():
    print()
    print("🚀 Investment Dashboard - Chart Data Generator")
    print()
    
    # Define tickers to generate data for
    # Add more tickers as needed
    tickers = [
        # Tech mega caps
        "NVDA", "AAPL", "MSFT", "META", "GOOGL", "AMZN", "TSLA", "AVGO",
        # Other tech
        "NFLX", "AMD", "INTC", "QCOM", "ADBE", "CRM", "CSCO", "TXN",
        # Finance
        "JPM", "BAC", "V", "MA", "GS",
        # Healthcare
        "UNH", "LLY", "JNJ", "ABBV",
        # Other
        "XOM", "CVX", "WMT", "PG", "KO", "PEP",
        # ETFs for reference
        "SPY", "QQQ", "IWM",
    ]
    
    print(f"Will generate data for {len(tickers)} tickers:")
    print(", ".join(tickers[:10]), "...\n")
    
    # Generate price data
    generate_prices(tickers, start_date="2010-01-01")
    
    # Generate dummy astro data
    generate_astro_dummy(tickers, start_date="2020-01-01", end_date="2024-12-31")
    
    print("=" * 60)
    print("✅ DONE! All data files generated.")
    print("=" * 60)
    print()
    print("Next steps:")
    print("  1. Run: streamlit run investment_dashboard.py")
    print("  2. Select a ticker in the dashboard")
    print("  3. Charts will now display with:")
    print("     ✓ Price + Analog overlay")
    print("     ✓ Pivot markers (if pivots.parquet exists)")
    print("     ✓ Astro color-coded lines")
    print("     ✓ Bull/Bear astro bars")
    print()
    print("Note: Astro data is currently dummy/synthetic.")
    print("Replace with real astro calculations when ready.")
    print()


if __name__ == "__main__":
    main()
