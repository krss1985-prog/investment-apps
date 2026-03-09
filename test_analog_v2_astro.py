#!/usr/bin/env python3
"""Test analog v2 with astro feature matching on multiple tickers."""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
sys.path.insert(0, '.')

from cycle_app.analog_engine import (
    find_best_analog_year, 
    find_best_analog_year_with_astro, 
    build_analog_forecast_path,
    classify_analog_quality
)
from cycle_app.astro import planet_longitudes
from cycle_app.config import AppConfig
import yfinance as yf

def test_analog_v2(ticker, lookback_days=60):
    """Test both v1 and v2 on a ticker."""
    print(f"\n{'='*70}")
    print(f"Testing {ticker} (lookback={lookback_days} days)")
    print(f"{'='*70}")
    
    # Download data
    try:
        df = yf.download(ticker, period="5y", progress=False)
        print(f"✓ Downloaded {ticker}: {len(df)} days")
    except Exception as e:
        print(f"✗ Failed to download {ticker}: {e}")
        return
    
    # Prepare price_df - handle MultiIndex columns
    try:
        # Try to extract Close price
        if isinstance(df.columns, pd.MultiIndex):
            close_col = df[("Close", ticker)] if ("Close", ticker) in df.columns else df["Close"]
        else:
            close_col = df["Close"] if "Close" in df.columns else df["Adj Close"]
        
        dfx = pd.DataFrame({
            "date": pd.to_datetime(df.index).normalize(),
            "close": close_col.astype(float).values
        })
        price_df = dfx.dropna().copy()
        
        if len(price_df) < lookback_days:
            print(f"✗ Not enough data: {len(price_df)} rows < {lookback_days} lookback")
            return
            
        print(f"Price data: {len(price_df)} rows")
    except Exception as e:
        print(f"✗ Failed to prepare data: {e}")
        return
    
    today = price_df["date"].max()
    
    # ===== V1: Price-only =====
    print("\n[V1: Price-only matching]")
    try:
        res_v1 = find_best_analog_year(
            price_df=price_df,
            today=today,
            lookback_days=lookback_days,
            min_year=1980,
            doy_radius=10,
        )
        
        if res_v1["active_year"]:
            active_year_v1 = res_v1["active_year"]
            scores_v1 = res_v1["scores"]
            best_score_v1 = float(scores_v1["best_score"].iloc[0])
            quality_v1 = classify_analog_quality(scores_v1)
            
            print(f"  Active year: {active_year_v1}")
            print(f"  Top 5 years: {res_v1['top_years']}")
            print(f"  Best score: {best_score_v1:.4f} → {50 + best_score_v1*40:.1f}/100")
            print(f"  Quality: {quality_v1}")
        else:
            print("  No match found")
    except Exception as e:
        print(f"  Error: {e}")
        import traceback
        traceback.print_exc()
        res_v1 = None
    
    # ===== V2: Price + Astro =====
    print("\n[V2: Price + Astro matching]")
    try:
        # Build astro features from planetary data
        print("  Computing astro features...")
        
        cfg = AppConfig()
        
        # Compute lons (planetary data)
        lons = planet_longitudes(price_df["date"].values, list(cfg.planets), time_utc=cfg.astro_time_utc)
        
        if lons is None or lons.empty:
            print("  No astro data computed, skipping v2")
        else:
            # Prepare astro_features_df - use planet longitudes as features
            astro_features_df = lons.copy()
            astro_features_df = astro_features_df.rename(columns={"Date": "date"})
            astro_features_df["date"] = pd.to_datetime(astro_features_df["date"]).dt.normalize()
            
            print(f"  Astro features: {len(astro_features_df)} rows")
            print(f"  Features: {list(astro_features_df.columns)}")
            
            # Call v2
            res_v2 = find_best_analog_year_with_astro(
                price_df=price_df,
                astro_features_df=astro_features_df,
                today=today,
                lookback_days=lookback_days,
                min_year=1980,
                doy_radius=10,
                w_price=0.7,
                w_astro=0.3,
            )
            
            if res_v2["active_year"]:
                active_year_v2 = res_v2["active_year"]
                scores_v2 = res_v2["scores"]
                best_score_v2 = float(scores_v2["best_score"].iloc[0])
                best_price_score = float(scores_v2["best_score_price"].iloc[0]) if "best_score_price" in scores_v2.columns else None
                best_astro_score = float(scores_v2["best_score_astro"].iloc[0]) if "best_score_astro" in scores_v2.columns else None
                quality_v2 = classify_analog_quality(scores_v2)
                
                print(f"  Active year: {active_year_v2}")
                print(f"  Top 5 years: {res_v2['top_years']}")
                print(f"  Best score: {best_score_v2:.4f} → {50 + best_score_v2*40:.1f}/100")
                if best_price_score is not None:
                    print(f"    Price score: {best_price_score:.4f}")
                if best_astro_score is not None:
                    print(f"    Astro score: {best_astro_score:.4f}")
                print(f"  Quality: {quality_v2}")
                
                # Check if astro changed the result
                if res_v1 and res_v1["active_year"] != active_year_v2:
                    print(f"  ⚠ Astro CHANGED active year: {res_v1['active_year']} → {active_year_v2}")
                
                # Build forecast path
                try:
                    print("\n  Building forecast path...")
                    forecast_path = build_analog_forecast_path(
                        price_df=price_df,
                        scores=scores_v2,
                        active_year=active_year_v2,
                        forecast_days=60,
                    )
                    if forecast_path is not None and not forecast_path.empty:
                        print(f"  Forecast path: {len(forecast_path)} days")
                        print(f"    Analog anchor date: {forecast_path['analog_anchor_date'].iloc[0]}")
                        print(f"    Projected return: {forecast_path['analog_return'].iloc[-1]*100:.2f}%")
                except Exception as e_path:
                    print(f"  Forecast build failed: {e_path}")
            else:
                print("  No match found")
    except Exception as e:
        print(f"  Error: {e}")
        import traceback
        traceback.print_exc()


# Test on multiple tickers
if __name__ == "__main__":
    tickers = ["NVDA", "MSFT", "XOM", "GLD"]
    
    for ticker in tickers:
        test_analog_v2(ticker, lookback_days=60)
    
    print("\n" + "="*70)
    print("Test complete")
    print("="*70)

