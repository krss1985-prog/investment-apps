# Cycle MVP (Daily) — SPX + Nasdaq-100 — with Astro Confluence

This project builds an MVP that ranks equities by:
- MTF cycle fit (active cycle + phase stability)
- Seasonality/analog fit (best historical analog years + forward composite)
- Astro confluence (daily astro-state similarity to historic pivot environments)
- Structure/regime (trend phase + volatility penalties)

## What you get
- Streamlit app: ranked list + per-ticker detail
- CLI batch runner that exports rankings to CSV

## Quick start
1) Create venv + install deps:
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# mac/linux:
source venv/bin/activate

pip install -r requirements.txt
```

2) Run the app:
```bash
streamlit run app.py
```

3) (Optional) Batch run to generate rankings CSV:
```bash
python cli.py --universe sp500+ndx100 --years 25 --lookback_days 180
```

## Notes / reality check
- This is daily/macro. Not intraday.
- Turn windows are probabilistic (bands), not single dates.
- Astro is used as confluence: similarity-to-pivot-environment vs similarity-to-non-pivot.
- Default tolerances: pivot window ±3 days, aspect orb 2°.

## Data + caching
- Prices are cached under `data_cache/prices/<TICKER>.csv`
- Ticker lists cached under `data_cache/tickers/`

## If ticker scraping fails
The app tries to scrape lists from Wikipedia via `pandas.read_html`.
If your environment blocks it, place your own CSV lists under:
- `data_cache/tickers/sp500.csv` with a `Symbol` column
- `data_cache/tickers/ndx100.csv` with a `Symbol` column
