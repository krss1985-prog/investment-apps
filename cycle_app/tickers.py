from __future__ import annotations
import os
import pandas as _pd
from .utils import ensure_dir

TICKER_DIR = os.path.join("data_cache","tickers")

def _load_cached(path: str) -> list[str] | None:
    if os.path.exists(path):
        try:
            df = _pd.read_csv(path)
            col = "Symbol" if "Symbol" in df.columns else df.columns[0]
            syms = df[col].astype(str).str.strip().tolist()
            syms = [s.replace(".","-") for s in syms if s and s != "nan"]
            return sorted(set(syms))
        except Exception:
            return None
    return None

def _save_cached(path: str, syms: list[str]) -> None:
    ensure_dir(os.path.dirname(path))
    _pd.DataFrame({"Symbol": syms}).to_csv(path, index=False)

def get_sp500() -> list[str]:
    """Try scrape from Wikipedia; fallback to cached file if present."""
    cache = os.path.join(TICKER_DIR, "sp500.csv")
    cached = _load_cached(cache)
    if cached:
        return cached
    # try scrape
    try:
        tables = _pd.read_html("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")
        df = tables[0]
        syms = df["Symbol"].astype(str).str.strip().tolist()
        syms = [s.replace(".","-") for s in syms]
        syms = sorted(set(syms))
        _save_cached(cache, syms)
        return syms
    except Exception:
        # minimal fallback (keeps app runnable)
        return ["AAPL","MSFT","AMZN","NVDA","GOOGL","META","BRK-B","JPM","XOM","UNH"]

def get_ndx100() -> list[str]:
    cache = os.path.join(TICKER_DIR, "ndx100.csv")
    cached = _load_cached(cache)
    if cached:
        return cached
    try:
        # common Wikipedia source
        tables = _pd.read_html("https://en.wikipedia.org/wiki/Nasdaq-100")
        # pick the table that has Ticker column
        df = None
        for t in tables:
            cols = [c.lower() for c in t.columns.astype(str)]
            if any("ticker" in c for c in cols) or any("symbol" in c for c in cols):
                df = t
                break
        if df is None:
            raise ValueError("No ticker table found")
        # normalize column name
        col = None
        for c in df.columns:
            if str(c).lower() in ("ticker","ticker symbol","symbol"):
                col = c
                break
        if col is None:
            col = df.columns[0]
        syms = df[col].astype(str).str.strip().tolist()
        syms = [s.replace(".","-") for s in syms]
        syms = sorted(set([s for s in syms if s and s != 'nan']))
        _save_cached(cache, syms)
        return syms
    except Exception:
        return ["AAPL","MSFT","AMZN","NVDA","TSLA","AVGO","COST","NFLX","GOOGL","META"]

def get_universe(universe: str) -> list[str]:
    u = universe.lower().replace(" ", "")
    if u in ("sp500","spx","spx500"):
        return get_sp500()
    if u in ("ndx100","nasdaq100","ndx"):
        return get_ndx100()
    # Oslo OBX index (cached csv expected at data_cache/tickers/obx.csv)
    if u in ("obx","obx100","oslo","osebx"):
        cache = os.path.join(TICKER_DIR, "obx.csv")
        cached = _load_cached(cache)
        if cached:
            return cached
        # if no cache present, return a small safe fallback
        return ["EQNR.OL","NHY.OL","ORSTED.CO","TGS.OL"]
    # Russell universes
    if u in ("russell2000","r2k","rus2000"):
        cache = os.path.join(TICKER_DIR, "russell2000.csv")
        cached = _load_cached(cache)
        if cached:
            return cached
        return ["IWM"]
    if u in ("russell1000","r1k","rus1000"):
        cache = os.path.join(TICKER_DIR, "russell1000.csv")
        cached = _load_cached(cache)
        if cached:
            return cached
        return ["IWB"]
    if u in ("sp500+ndx100","spx+ndx","spx+nasdaq100"):
        return sorted(set(get_sp500()) | set(get_ndx100()))
    raise ValueError(f"Unknown universe: {universe}")


def get_obx() -> list[str]:
    cache = os.path.join(TICKER_DIR, "obx.csv")
    cached = _load_cached(cache)
    if cached:
        return cached
    # fallback minimal hvis fil mangler
    return ["EQNR.OL","DNB.OL","NHY.OL","TEL.OL","YAR.OL","KOG.OL"]


def get_russell2000() -> list[str]:
    cache = os.path.join(TICKER_DIR, "russell2000.csv")
    cached = _load_cached(cache)
    if cached:
        return cached
    # fallback mini-list
    return ["IWM","TNA","RUT","ARKK"]


def get_russell1000() -> list[str]:
    cache = os.path.join(TICKER_DIR, "russell1000.csv")
    cached = _load_cached(cache)
    if cached:
        return cached
    return ["IWB","SPY","QQQ"]
