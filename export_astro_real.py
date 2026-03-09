"""
Export REAL astro data using Jenkins/LoV/planet-matching algorithms.
Computes astro ONCE for date range, then duplicates for all tickers.
Much faster than per-ticker computation.
"""
import pandas as pd
import os
from datetime import datetime
from cycle_app.astro import build_ephemeris_df, planet_longitudes, astro_combo_scores_for_date


def export_real_astro(start_date: str = "2015-01-01", end_date: str = "2024-12-31"):
    """
    Compute real astro events ONCE for the date range, then broadcast to all tickers.
    This is much more efficient since astro is global (not ticker-specific).
    """
    print("=" * 70)
    print("REAL ASTRO DATA EXPORT")
    print("Using Jenkins/LoV/Planet-Matching Algorithms")
    print("=" * 70)
    print()
    
    # Load tickers from ranking
    if not os.path.exists("reports/ranking.csv"):
        print("❌ No ranking.csv found. Run 'Run ranking' in main app first!")
        return
    
    ranking_df = pd.read_csv("reports/ranking.csv")
    tickers = ranking_df["Ticker"].unique().tolist()
    print(f"Found {len(tickers)} tickers in ranking.csv")
    print()
    
    # Convert dates
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    
    print(f"Computing astro from {start.date()} to {end.date()}...")
    print(f"Date range: {(end - start).days} days")
    print()
    
    # Build ephemeris ONCE for entire date range
    print("Step 1: Building ephemeris (planet positions)...")
    print("  This may take 5-10 minutes for 10 years of daily data...")
    print("  Progress indicators:")
    
    try:
        eph_df = build_ephemeris_df(
            start=start,
            end=end,
            planets=["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"],
            time_utc="00:00",
            orb=2.0
        )
        
        print(f"  ✅ Ephemeris computed: {len(eph_df)} days")
        print()
        
    except Exception as e:
        print(f"❌ Ephemeris failed: {e}")
        return
    
    # Get planet longitudes
    print("Step 2: Computing planet longitudes...")
    try:
        lons = planet_longitudes(
            pd.DatetimeIndex(eph_df["Date"].values),
            planets=["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"],
            time_utc="00:00"
        )
        print(f"  ✅ Longitudes computed: {len(lons)} days")
        print()
    except Exception as e:
        print(f"❌ Longitude computation failed: {e}")
        return
    
    # Score each date for bull/bear combos
    print("Step 3: Scoring bull/bear combinations...")
    astro_rows = []
    
    total_dates = len(lons)
    for idx, (_, row) in enumerate(lons.iterrows(), 1):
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
                "date": date_val,
                "bull_score": float(bull_score),
                "bear_score": float(bear_score),
                "astro_score": float(astro_score),
                "astro_bias": astro_bias,
            })
            
            # Progress indicator
            if idx % 365 == 0:
                print(f"  Progress: {idx}/{total_dates} days ({idx*100//total_dates}%)", flush=True)
                
        except Exception as e_date:
            # Skip individual dates that fail
            continue
    
    print(f"  ✅ Scored {len(astro_rows)} dates")
    print()
    
    if not astro_rows:
        print("❌ No astro scores computed!")
        return
    
    # Create base astro dataframe
    astro_df = pd.DataFrame(astro_rows)
    
    # Broadcast to all tickers
    print(f"Step 4: Broadcasting astro data to {len(tickers)} tickers...")
    
    all_ticker_astro = []
    for ticker in tickers:
        ticker_df = astro_df.copy()
        ticker_df["ticker"] = ticker
        all_ticker_astro.append(ticker_df)
    
    # Combine and reorder columns
    final_df = pd.concat(all_ticker_astro, ignore_index=True)
    final_df = final_df[["ticker", "date", "bull_score", "bear_score", "astro_score", "astro_bias"]]
    
    # Save
    os.makedirs("data", exist_ok=True)
    final_df.to_parquet("data/astro_events.parquet", index=False)
    
    print(f"  ✅ Broadcasted to all tickers")
    print()
    print("=" * 70)
    print(f"✅ SUCCESS!")
    print(f"   Total rows: {len(final_df):,}")
    print(f"   Tickers: {len(tickers)}")
    print(f"   Date range: {final_df['date'].min().date()} to {final_df['date'].max().date()}")
    print(f"   File: data/astro_events.parquet")
    print("=" * 70)
    print()
    print("Next steps:")
    print("  1. Refresh investment dashboard (it will auto-reload data)")
    print("  2. Charts will now show REAL astro coloring")
    print("  3. Bull/Bear bars will show actual Jenkins/LoV/planet patterns")
    print()


if __name__ == "__main__":
    print()
    
    # Export astro data with FORECAST (180 days into future)
    from datetime import datetime, timedelta
    
    today = datetime.now()
    future_date = today + timedelta(days=180)
    
    # Export from 2015 to 180 days into future for forecast capability
    export_real_astro(
        start_date="2015-01-01",
        end_date=future_date.strftime("%Y-%m-%d")
    )
    
    print()
