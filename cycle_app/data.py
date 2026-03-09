from __future__ import annotations
import os, datetime as dt
import pandas as _pd
import yfinance as yf
from .utils import ensure_dir

PRICE_DIR = os.path.join("data_cache","prices")

def load_price(ticker: str) -> _pd.DataFrame | None:
    path = os.path.join(PRICE_DIR, f"{ticker}.csv")
    if os.path.exists(path):
        try:
            df = _pd.read_csv(path, parse_dates=["Date"])
            df = df.sort_values("Date")
            return df
        except Exception:
            return None
    return None

def save_price(ticker: str, df: _pd.DataFrame) -> None:
    ensure_dir(PRICE_DIR)
    path = os.path.join(PRICE_DIR, f"{ticker}.csv")
    df.to_csv(path, index=False)

def fetch_price_yahoo(ticker: str, years: int = 25) -> _pd.DataFrame:
    import datetime as dt

    end = dt.datetime.utcnow().date() + dt.timedelta(days=1)
    start = end - dt.timedelta(days=int(years * 365.25))

    df = yf.download(
        ticker,
        start=str(start),
        end=str(end),
        auto_adjust=False,
        progress=False
    )

    if df is None or df.empty:
        raise ValueError(f"No data for {ticker}")

    # Ensure Date is a column (yfinance may return Date as index)
    if isinstance(df.index, _pd.DatetimeIndex):
        df = df.reset_index()

    # Normalize column names (handle MultiIndex / tuples)
    if isinstance(df.columns, _pd.MultiIndex):
        df.columns = [" ".join([str(x) for x in col if x is not None]).strip() for col in df.columns]
    else:
        df.columns = [str(c).strip() for c in df.columns]

    # Helper to pick a column by prefix/exact match
    def pick_col(prefix: str) -> str | None:
        if prefix in df.columns:
            return prefix
        for c in df.columns:
            if str(c).startswith(prefix):
                return c
        return None

    date_col = "Date" if "Date" in df.columns else None
    close_col = pick_col("Close")
    open_col = pick_col("Open")
    high_col = pick_col("High")
    low_col = pick_col("Low")
    adj_col = pick_col("Adj Close")
    vol_col = pick_col("Volume")

    if date_col is None:
        raise ValueError("Missing Date column after normalization")
    if close_col is None:
        raise ValueError("Missing Close column after normalization")
    if adj_col is None:
        adj_col = close_col

    # Ensure volume column exists (create if missing)
    if vol_col is None:
        df["Volume"] = _pd.NA
        vol_col = "Volume"

    df = df[[date_col, open_col, high_col, low_col, close_col, adj_col, vol_col]].copy()
    df.columns = ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]
    df["Date"] = _pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)

    return df

def get_price(ticker: str, years: int = 25, refresh: bool=False) -> _pd.DataFrame:
    cached = load_price(ticker)
    if cached is not None and not refresh:
        # if cache too short, refresh
        if len(cached) > 252 * min(years, 3):
            return cached
    df = fetch_price_yahoo(ticker, years=years)
    save_price(ticker, df)
    return df


def get_benchmark_returns(ticker: str = "QQQ", years: int = 25, refresh: bool=False) -> _pd.DataFrame:
    """
    Returns DataFrame with Date + Ret20/Ret60/Ret120 for benchmark (Adj Close based).
    Cached like any other ticker.
    """
    df = get_price(ticker, years=years, refresh=refresh)
    df["Date"] = _pd.to_datetime(df["Date"]).dt.normalize()
    px = df["Adj Close"].fillna(df["Close"]).astype(float)

    out = _pd.DataFrame({"Date": df["Date"]})
    out["Ret20"] = px.pct_change(20)
    out["Ret60"] = px.pct_change(60)
    out["Ret120"] = px.pct_change(120)
    out = out.dropna().reset_index(drop=True)
    return out
