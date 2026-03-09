from __future__ import annotations
import argparse, os
import pandas as pd
from tqdm import tqdm

from cycle_app.config import AppConfig
from cycle_app.tickers import get_universe
from cycle_app.data import get_price
from cycle_app.scoring import score_ticker

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="sp500+ndx100")
    ap.add_argument("--years", type=int, default=25)
    ap.add_argument("--lookback_days", type=int, default=180)
    ap.add_argument("--max_tickers", type=int, default=600)
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()

    cfg = AppConfig()
    cfg.universe = args.universe
    cfg.years = args.years
    cfg.lookback_days = args.lookback_days

    syms = get_universe(cfg.universe)[:args.max_tickers]
    scores = []
    for t in tqdm(syms, desc="Scoring"):
        try:
            df = get_price(t, years=cfg.years, refresh=args.refresh)
            df["Date"] = pd.to_datetime(df["Date"])
            scores.append(score_ticker(df, t, cfg))
        except Exception:
            pass

    rows = []
    for s in scores:
        rows.append({
            "Ticker": s.ticker,
            "Total": s.total,
            "MTF": s.mtf,
            "Analog": s.analog,
            "Astro": s.astro,
            "Structure": s.structure,
            "CycleDays": s.cycle_len,
            "NextTurnWindow": s.next_turn,
            "TurnBias": s.bias,
            "AnalogYears": s.analog_years,
        })
    df_out = pd.DataFrame(rows).sort_values("Total", ascending=False).reset_index(drop=True)

    os.makedirs("reports", exist_ok=True)
    out = os.path.join("reports", "ranking.csv")
    df_out.to_csv(out, index=False)
    print(f"Wrote {out} ({len(df_out)} rows)")

if __name__ == "__main__":
    main()
