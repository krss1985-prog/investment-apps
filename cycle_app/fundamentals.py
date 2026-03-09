from __future__ import annotations
import os
import time
import yfinance as yf
from .utils import ensure_dir, read_json, write_json

META_DIR = os.path.join("data_cache", "meta")


def get_ticker_meta(ticker: str, refresh: bool = False) -> dict:
    ensure_dir(META_DIR)
    path = os.path.join(META_DIR, f"{ticker}.json")

    if (not refresh) and os.path.exists(path):
        meta = read_json(path, default={})
        if meta:
            return meta

    # fetch from yahoo
    info = {}
    try:
        info = yf.Ticker(ticker).info or {}
    except Exception:
        info = {}

    meta = {
        "ticker": ticker,
        "sector": info.get("sector", "Unknown") or "Unknown",
        "industry": info.get("industry", "Unknown") or "Unknown",
        "marketCap": info.get("marketCap", None),
    }
    write_json(path, meta)

    # light throttle
    time.sleep(0.15)
    return meta
