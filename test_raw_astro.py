#!/usr/bin/env python
import sys
sys.path.insert(0, '.')
from cycle_app.config import AppConfig
from cycle_app.data import get_price
from cycle_app.astro_engine import astro_pivot_confluence_v1, AstroConfig as AstroEngineConfig
from cycle_app.astro import planet_longitudes
import pandas as pd
import numpy as np

cfg = AppConfig()

for ticker in ["NVDA", "MSFT"]:
    try:
        df = get_price(ticker, years=2)
        dfx = df.dropna(subset=["Date"]).copy()
        dates = pd.to_datetime(dfx["Date"]).dt.normalize()
        if len(dates) > 900:
            dates = dates.iloc[-900:]
        
        lons = planet_longitudes(pd.DatetimeIndex(dates.values), list(cfg.planets), time_utc=cfg.astro_time_utc)
        
        # Build astro_events_df
        rows = []
        aspects_map = {0: "conj", 180: "opp", 90: "sq", 60: "tri", 120: "tri"}
        orb = float(cfg.aspect_orb_deg)
        for _, r in lons.iterrows():
            row_date = pd.to_datetime(r["Date"]).normalize()
            pls = [p for p in r.index if p != "Date"]
            for i in range(len(pls)):
                for j in range(i + 1, len(pls)):
                    a = pls[i]; b = pls[j]
                    try:
                        la = float(r[a]); lb = float(r[b])
                    except:
                        continue
        astro_events_df = pd.DataFrame(rows)
        
        # price_df
        price_df = dfx[["Date", "Adj Close"]].copy()
        price_df.columns = ["date", "close"]
        
        # Run engine
        a_cfg = AstroEngineConfig(
            pivot_window=int(cfg.turn_tolerance_days) + 1,
            smear_back=1,
            smear_fwd=4,
        )
        astro_res = astro_pivot_confluence_v1(
            price_df=price_df.reset_index().rename(columns={"index":"date"}) if "date" not in price_df.columns else price_df,
            pivots_df=pd.DataFrame(columns=["date", "pivot_type"]),
            astro_events_df=astro_events_df,
            config=a_cfg
        )
        
        raw_astro = float(astro_res.daily["astro_score"].iloc[-1])
        print(f"{ticker}: raw_astro = {raw_astro:.4f} → * 3 = {raw_astro * 3:.2f}")
    except Exception as e:
        print(f"{ticker}: ERROR {e}")
