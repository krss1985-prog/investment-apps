"""
Export price and astro data for investment dashboard charts.
Run this after completing a ranking to generate data files for charts.
"""
import pandas as pd
import os
from cycle_app.data import get_price
from cycle_app.pivots import detect_pivots
from cycle_app.astro import build_ephemeris_df, planet_longitudes, astro_combo_scores_for_date


def export_prices_for_dashboard(tickers: list[str], years: int = 10):
    """
    Export daily prices for all tickers to data/prices_daily.parquet
    Format: ['date', 'Ticker', 'close']
    """
    print(f"Exporting prices for {len(tickers)} tickers...")
    
    all_prices = []
    
    for i, ticker in enumerate(tickers, 1):
        try:
            df = get_price(ticker, years=years, refresh=False)
            if df.empty:
                continue
            
            # Prepare format
            price_df = df.copy()
            price_df = price_df.dropna(subset=["Date", "Close"])
            price_df["date"] = pd.to_datetime(price_df["Date"]).dt.normalize()
            price_df["Ticker"] = ticker
            price_df["close"] = price_df["Adj Close"].fillna(price_df["Close"]).astype(float)
            
            # Keep only needed columns
            price_df = price_df[["date", "Ticker", "close"]].copy()
            
            all_prices.append(price_df)
            
            if i % 10 == 0:
                print(f"  Processed {i}/{len(tickers)} tickers...")
                
        except Exception as e:
            print(f"  Failed {ticker}: {e}")
            continue
    
    if not all_prices:
        print("No price data to export!")
        return
    
    # Combine and save
    combined = pd.concat(all_prices, ignore_index=True)
    os.makedirs("data", exist_ok=True)
    combined.to_parquet("data/prices_daily.parquet", index=False)
    print(f"✅ Exported {len(combined)} price rows to data/prices_daily.parquet")


def export_pivots_for_dashboard(tickers: list[str], years: int = 10, order: int = 5, min_sep: int = 20):
    """
    Export pivot points for all tickers to data/pivots.parquet
    Format: ['ticker', 'date', 'type'] where type is 'H' or 'L'
    """
    print(f"Exporting pivots for {len(tickers)} tickers...")
    
    all_pivots = []
    
    for i, ticker in enumerate(tickers, 1):
        try:
            df = get_price(ticker, years=years, refresh=False)
            if df.empty or len(df) < 60:
                continue
            
            # Detect pivots
            pivots = detect_pivots(df, order=order, min_sep=min_sep)
            if pivots.empty:
                continue
            
            # Format output
            pivot_df = pivots.copy()
            pivot_df["ticker"] = ticker
            pivot_df["date"] = pd.to_datetime(pivot_df["Date"]).dt.normalize()
            pivot_df["type"] = pivot_df["Type"]
            
            pivot_df = pivot_df[["ticker", "date", "type"]].copy()
            all_pivots.append(pivot_df)
            
            if i % 10 == 0:
                print(f"  Processed {i}/{len(tickers)} tickers...")
                
        except Exception as e:
            print(f"  Failed {ticker}: {e}")
            continue
    
    if not all_pivots:
        print("No pivot data to export!")
        return
    
    # Combine and save
    combined = pd.concat(all_pivots, ignore_index=True)
    os.makedirs("data", exist_ok=True)
    combined.to_parquet("data/pivots.parquet", index=False)
    print(f"✅ Exported {len(combined)} pivot points to data/pivots.parquet")


def export_astro_for_dashboard(tickers: list[str], years: int = 10):
    """
    Export astro events for all tickers to data/astro_events.parquet
    Format: ['ticker', 'date', 'bull_score', 'bear_score', 'astro_score', 'astro_bias']
    
    Uses real astro calculations from cycle_app.astro
    """
    print(f"Exporting REAL astro events for {len(tickers)} tickers...")
    print("(Using actual Jenkins/LoV/planet-matching logic)")
    
    all_astro = []
    
    for i, ticker in enumerate(tickers, 1):
        try:
            df = get_price(ticker, years=years, refresh=False)
            if df.empty or len(df) < 60:
                continue
            
            # Get date range
            df["Date"] = pd.to_datetime(df["Date"])
            start_date = df["Date"].min()
            end_date = df["Date"].max()
            
            # Build REAL astro ephemeris for entire date range
            print(f"  {ticker}: Computing ephemeris from {start_date.date()} to {end_date.date()}...", flush=True)
            
            try:
                # Build ephemeris with actual planet positions and combo scoring
                eph_df = build_ephemeris_df(
                    start=start_date,
                    end=end_date,
                    planets=["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"],
                    time_utc="00:00",
                    orb=2.0
                )
                
                if eph_df.empty:
                    print(f"  {ticker}: No ephemeris data generated", flush=True)
                    continue
                
                # Get planet longitudes for combo scoring
                lons = planet_longitudes(
                    pd.DatetimeIndex(eph_df["Date"].values),
                    planets=["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"],
                    time_utc="00:00"
                )
                
                # Score each date for bull/bear combos
                astro_rows = []
                for idx, row in lons.iterrows():
                    try:
                        date_val = pd.to_datetime(row["Date"]).normalize()
                        combo_scores = astro_combo_scores_for_date(lons, date_val, orb=2.0)
                        
                        bull_score = combo_scores["bull"]
                        bear_score = combo_scores["bear"]
                        astro_score = bull_score - bear_score
                        
                        # Determine bias
                        if astro_score > 15:
                            astro_bias = "bull"
                        elif astro_score < -15:
                            astro_bias = "bear"
                        else:
                            astro_bias = "neutral"
                        
                        astro_rows.append({
                            "ticker": ticker,
                            "date": date_val,
                            "bull_score": float(bull_score),
                            "bear_score": float(bear_score),
                            "astro_score": float(astro_score),
                            "astro_bias": astro_bias,
                        })
                    except Exception as e_date:
                        # Skip individual dates that fail
                        continue
                
                if astro_rows:
                    all_astro.append(pd.DataFrame(astro_rows))
                    print(f"  {ticker}: ✅ {len(astro_rows)} astro events computed", flush=True)
                
            except Exception as e_eph:
                print(f"  {ticker}: Ephemeris failed: {e_eph}", flush=True)
                continue
            
            if i % 5 == 0:
                print(f"  === Progress: {i}/{len(tickers)} tickers processed ===", flush=True)
                
        except Exception as e:
            print(f"  Failed {ticker}: {e}", flush=True)
            continue
    
    if not all_astro:
        print("⚠️  No astro data to export!")
        return
    
    # Combine and save
    combined = pd.concat(all_astro, ignore_index=True)
    os.makedirs("data", exist_ok=True)
    combined.to_parquet("data/astro_events.parquet", index=False)
    print()
    print(f"✅ Exported {len(combined)} REAL astro event rows to data/astro_events.parquet")
    print(f"   Bull/Bear scores computed using Jenkins/LoV/planet-matching algorithms")


def export_from_ranking_csv(ranking_path: str = "reports/ranking.csv", years: int = 10):
    """
    Read tickers from ranking.csv and export price + pivots + astro data.
    """
    if not os.path.exists(ranking_path):
        print(f"❌ Ranking file not found: {ranking_path}")
        print("Run 'Run ranking' in main app first!")
        return
    
    df = pd.read_csv(ranking_path)
    tickers = df["Ticker"].unique().tolist()
    
    print(f"Found {len(tickers)} tickers in ranking.csv")
    print()
    
    # Export prices
    export_prices_for_dashboard(tickers, years=years)
    print()
    
    # Export pivots
    export_pivots_for_dashboard(tickers, years=years)
    print()
    
    # Export REAL astro using cycle_app engine
    export_astro_for_dashboard(tickers, years=years)
    print()
    print("✅ Done! Charts will now work in investment_dashboard.py with:")
    print("   - REAL Price data (data/prices_daily.parquet)")
    print("   - REAL Pivot markers (data/pivots.parquet)")
    print("   - REAL Astro events with Jenkins/LoV/planet-matching (data/astro_events.parquet)")


if __name__ == "__main__":
    print("=" * 60)
    print("Export Price + Astro Data for Investment Dashboard Charts")
    print("=" * 60)
    print()
    
    # Option to export from ranking
    export_from_ranking_csv(years=10)
