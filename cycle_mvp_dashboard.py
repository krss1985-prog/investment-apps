from __future__ import annotations

import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
import yfinance as yf
from datetime import datetime, timedelta
import time
from dataclasses import dataclass
from pandas.tseries.offsets import BDay, MonthEnd


# =============================================================================
# Config
# =============================================================================
st.set_page_config(page_title="Cycle MVP Dashboard", layout="wide")

SCORES_TTL = 60 * 30  # 30 min cache
PRICE_PERIOD = "1y"
PRICE_INTERVAL = "1d"
HYBRID_W_CYCLE = 0.60
HYBRID_W_PRICE = 0.40
ALT_YF_TICKERS = {
    "CS": ["CS.TO", "CS.PA"],
    "IVN": ["IVN.TO"],
    "ABB": ["ABBN.SW", "ABB"],
}

CACHE_DIR = Path("_cache_prices")
CACHE_DIR.mkdir(exist_ok=True)


@dataclass
class CacheConfig:
    ttl_seconds: int = 6 * 60 * 60
    use_parquet: bool = True


CACHE_CFG = CacheConfig()


def _safe_name(s: str) -> str:
    return "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in s)


def _cache_key(yf_ticker: str, period: str, interval: str) -> str:
    return _safe_name(f"{yf_ticker}__{period}__{interval}")


def _cache_paths(key: str) -> tuple[Path, Path]:
    return (CACHE_DIR / f"{key}.parquet", CACHE_DIR / f"{key}.csv")


def _is_fresh(path: Path, ttl_seconds: int) -> bool:
    if not path.exists():
        return False
    age = time.time() - path.stat().st_mtime
    return age <= ttl_seconds


def _read_cached(parq: Path, csvp: Path) -> pd.DataFrame:
    try:
        if parq.exists():
            return pd.read_parquet(parq)
    except Exception:
        pass
    try:
        if csvp.exists():
            return pd.read_csv(csvp)
    except Exception:
        pass
    return pd.DataFrame()


def _write_cached(df: pd.DataFrame, parq: Path, csvp: Path) -> None:
    if df is None or df.empty:
        return
    out = df.copy()
    try:
        out.to_parquet(parq, index=False)
        return
    except Exception:
        pass
    try:
        out.to_csv(csvp, index=False)
    except Exception:
        pass


def cache_stats() -> dict:
    files = list(CACHE_DIR.glob("*"))
    return {
        "dir": str(CACHE_DIR.resolve()),
        "files": len(files),
        "size_mb": round(sum(f.stat().st_size for f in files) / (1024 * 1024), 2) if files else 0.0,
    }

# -----------------------------
# Ticker resolver: US + Europa + Euronext + Oslo
# -----------------------------
YF_SUFFIX_BY_REGION = {
    "US": "",
    "USA": "",
    "GLOBAL": "",
    "UK": ".L",
    "GB": ".L",
    "NORWAY": ".OL",
    "NO": ".OL",
    "OSLO": ".OL",
    "SWEDEN": ".ST",
    "SE": ".ST",
    "DENMARK": ".CO",
    "DK": ".CO",
    "FINLAND": ".HE",
    "FI": ".HE",
    "FRANCE": ".PA",
    "FR": ".PA",
    "NETHERLANDS": ".AS",
    "NL": ".AS",
    "BELGIUM": ".BR",
    "BE": ".BR",
    "GERMANY": ".DE",
    "DE": ".DE",
    "ITALY": ".MI",
    "IT": ".MI",
    "SPAIN": ".MC",
    "ES": ".MC",
    "SWITZERLAND": ".SW",
    "CH": ".SW",
}

YF_TICKER_ALIASES = {
    "GLEN": "GLEN.L",
    "ANTO": "ANTO.L",
    "BOL": "BOL.ST",
    "NHY": "NHY.OL",
    "EQNR": "EQNR.OL",
    "VAR": "VAR.OL",
    "AKERBP": "AKRBP.OL",
    "DNB": "DNB.OL",
    "TOM": "TOM.OL",
    "MOWI": "MOWI.OL",
    "SALM": "SALM.OL",
    "YAR": "YAR.OL",
    "ORK": "ORK.OL",
}


def resolve_yf_ticker(ticker: str, region: str | None = None) -> str:
    if ticker is None:
        return ""
    tk = str(ticker).strip().upper().replace(".", "-")
    if tk in YF_TICKER_ALIASES:
        return YF_TICKER_ALIASES[tk]

    reg = (region or "").strip().upper()
    if "OSLO" in reg or "NOR" in reg or reg == "NO":
        suf = ".OL"
    elif "UK" in reg or reg == "GB":
        suf = ".L"
    elif "SWE" in reg or reg == "SE":
        suf = ".ST"
    elif "DEN" in reg or reg == "DK":
        suf = ".CO"
    elif "FIN" in reg or reg == "FI":
        suf = ".HE"
    elif "FRA" in reg or reg == "FR":
        suf = ".PA"
    elif "NETH" in reg or reg == "NL":
        suf = ".AS"
    elif "BEL" in reg or reg == "BE":
        suf = ".BR"
    elif "GER" in reg or reg == "DE":
        suf = ".DE"
    elif "ITA" in reg or reg == "IT":
        suf = ".MI"
    elif "SPA" in reg or reg == "ES":
        suf = ".MC"
    elif "SWI" in reg or reg == "CH":
        suf = ".SW"
    else:
        suf = ""

    if "." in tk and len(tk.split(".")[-1]) in (2, 3):
        return tk.replace("-", ".")
    return (tk.replace("-", ".")) + suf if suf else tk.replace("-", ".")


def dedupe_by_ticker(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "ticker" not in df.columns:
        return df
    out = df.copy()
    out["ticker"] = out["ticker"].astype(str).str.strip().str.upper().str.replace(".", "-", regex=False)
    return out.drop_duplicates(subset=["ticker"], keep="first")


def seasonal_cycle_score(commodity: str, dt: datetime) -> float:
    c = (commodity or "").strip().lower()
    m = dt.month
    if c == "gold":
        if m in [11, 12, 1, 2]:
            return 60
        if m in [3, 4, 5, 6]:
            return 45
        if m in [7, 8]:
            return 50
        if m in [9, 10]:
            return 55
    if c in ["oil", "natgas"]:
        if m in [1, 2, 3, 10, 11, 12]:
            return 58
        if m in [4, 5, 6]:
            return 50
        if m in [7, 8, 9]:
            return 47
    if c == "copper":
        if m in [1, 2, 3]:
            return 58
        if m in [4, 5]:
            return 54
        if m in [6, 7, 8, 9]:
            return 46
        if m in [10, 11, 12]:
            return 52
    return 50.0


def next_windows(dt: datetime, horizon: str) -> str:
    if horizon == "1–5d":
        w1s = (dt + BDay(1)).date()
        w1e = (dt + BDay(5)).date()
        w2s = (dt + BDay(8)).date()
        w2e = (dt + BDay(12)).date()
        return f"{w1s} → {w1e} | {w2s} → {w2e}"
    if horizon == "2–6w":
        w1s = (dt + BDay(10)).date()
        w1e = (dt + BDay(20)).date()
        w2s = (dt + BDay(25)).date()
        w2e = (dt + BDay(35)).date()
        me = (pd.Timestamp(dt) + MonthEnd(0)).date()
        me2 = (pd.Timestamp(dt) + MonthEnd(1)).date()
        return f"{w1s} → {w1e} | {w2s} → {w2e} | M-end: {me} / {me2}"
    w1s = (dt + BDay(40)).date()
    w1e = (dt + BDay(80)).date()
    w2s = (dt + BDay(90)).date()
    w2e = (dt + BDay(140)).date()
    return f"{w1s} → {w1e} | {w2s} → {w2e}"


def cycle_proxy_from_price(px: pd.DataFrame) -> float:
    if px is None or px.empty or "close" not in px.columns:
        return 50.0
    close = px["close"].astype(float).dropna()
    if len(close) < 120:
        return 50.0

    x = close.values
    ma = pd.Series(x).rolling(30).mean().bfill().values
    d = x - ma
    d = (d - d.mean())
    if np.std(d) == 0:
        return 50.0

    lags = range(10, 61)
    ac = []
    for lag in lags:
        a = d[:-lag]
        b = d[lag:]
        if len(a) < 50:
            continue
        ac.append(np.corrcoef(a, b)[0, 1])
    if not ac:
        return 50.0

    strength = float(np.nanmax(np.abs(ac)))
    score = 50.0 + 10.0 * (strength - 0.3)
    return float(np.clip(score, 40.0, 60.0))


def compute_price_component(px: pd.DataFrame) -> tuple[float, str]:
    if px is None or px.empty or "close" not in px.columns:
        return 50.0, "Neutral"
    close = px["close"].astype(float).dropna()
    if len(close) < 60:
        return 50.0, "Neutral"

    r = close.pct_change().dropna()
    vol = float(r.tail(60).std())

    ma20 = float(close.rolling(20).mean().iloc[-1])
    ma60 = float(close.rolling(60).mean().iloc[-1])
    last = float(close.iloc[-1])

    mom20 = float((close.iloc[-1] / close.iloc[-21]) - 1.0) if len(close) > 21 else 0.0
    mom60 = float((close.iloc[-1] / close.iloc[-61]) - 1.0) if len(close) > 61 else 0.0

    peak60 = float(close.tail(60).max())
    dd60 = (last / peak60) - 1.0 if peak60 > 0 else 0.0

    if last > ma20 > ma60:
        bias = "Bull"
    elif last < ma20 < ma60:
        bias = "Bear"
    else:
        bias = "Neutral"

    trend = 0.0
    if last > ma60:
        trend += 20.0
    if ma20 > ma60:
        trend += 20.0

    mom = 20.0 + 10.0 * (mom20 / 0.05) + 10.0 * (mom60 / 0.10)
    mom = float(np.clip(mom, 0.0, 40.0))

    risk = 20.0
    risk -= 10.0 * (vol / 0.02)
    risk -= 10.0 * (abs(dd60) / 0.10)
    risk = float(np.clip(risk, 0.0, 20.0))

    score = float(np.clip(trend + mom + risk, 0.0, 100.0))
    return score, bias


# =============================================================================
# Helpers: file + parsing
# =============================================================================
def _here() -> Path:
    return Path(__file__).resolve().parent


def pick_existing(*candidates: str) -> str:
    """Return first existing path among candidates (cwd or script folder)."""
    for c in candidates:
        p = Path(c)
        if p.exists():
            return str(p)
    here = _here()
    for c in candidates:
        p = here / c
        if p.exists():
            return str(p)
    # Helpful error
    here_files = [f.name for f in here.glob("*.csv")]
    st.error(
        "Could not find any of these files: "
        + ", ".join(candidates)
        + f"\n\nScript folder: {here}\nCSV files there: {here_files[:200]}"
    )
    st.stop()
    raise RuntimeError("unreachable")


def norm_ticker_series(s: pd.Series) -> pd.Series:
    return (
        s.astype(str)
        .str.replace("\ufeff", "", regex=False)  # BOM
        .str.strip()
        .str.upper()
        .str.replace(".", "-", regex=False)      # BRK.B -> BRK-B
    )


def read_csv_flexible(path: str | Path) -> pd.DataFrame:
    """
    Robust CSV reader for both comma and semicolon separated files.
    Avoid sep=None dialect issues by simple first-line heuristic.
    """
    p = Path(path)
    if not p.exists():
        return pd.DataFrame()

    first = p.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
    first_line = first[0] if first else ""
    sep = ";" if first_line.count(";") > first_line.count(",") else ","

    df = pd.read_csv(p, comment="#", sep=sep)
    # If it collapsed into a single column, try the other sep
    if df.shape[1] <= 1:
        sep2 = "," if sep == ";" else ";"
        df = pd.read_csv(p, comment="#", sep=sep2)
    df.columns = [str(c).strip() for c in df.columns]
    return df


# =============================================================================
# Taxonomy + Chain building
# =============================================================================
def load_taxonomy(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [str(c).strip() for c in df.columns]

    if "ticker" not in df.columns:
        st.error(f"taxonomy file missing 'ticker' column. Found: {list(df.columns)}")
        st.stop()

    # Normalize fields if present
    for c in ["name", "sector", "subsector", "region", "commodity_link", "value_chain_stage"]:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()

    df["ticker"] = norm_ticker_series(df["ticker"])
    return df


def seed_chains_from_taxonomy_csv(tax: pd.DataFrame, seed_path: str = "taxonomy.csv") -> pd.DataFrame:
    """
    Copy commodity_link/value_chain_stage from taxonomy.csv into taxonomy_auto rows (if tickers overlap).
    This helps if taxonomy_auto.csv is a "universe" file without chain fields.
    """
    p = Path(seed_path)
    if not p.exists():
        p2 = _here() / seed_path
        if not p2.exists():
            return tax
        p = p2

    seed = pd.read_csv(p)
    seed.columns = [str(c).strip() for c in seed.columns]
    if "ticker" not in seed.columns:
        return tax
    if "commodity_link" not in seed.columns or "value_chain_stage" not in seed.columns:
        return tax

    seed["ticker"] = norm_ticker_series(seed["ticker"])
    keep = seed[["ticker", "commodity_link", "value_chain_stage"]].copy()
    keep["commodity_link"] = keep["commodity_link"].astype(str).str.strip()
    keep["value_chain_stage"] = keep["value_chain_stage"].astype(str).str.strip()

    out = tax.copy()
    out["ticker"] = norm_ticker_series(out["ticker"])

    if "commodity_link" not in out.columns:
        out["commodity_link"] = ""
    if "value_chain_stage" not in out.columns:
        out["value_chain_stage"] = ""

    out = out.merge(keep, on="ticker", how="left", suffixes=("", "_seed"))
    out["commodity_link"] = out["commodity_link_seed"].fillna(out["commodity_link"])
    out["value_chain_stage"] = out["value_chain_stage_seed"].fillna(out["value_chain_stage"])
    out = out.drop(columns=[c for c in out.columns if c.endswith("_seed")], errors="ignore")
    return out


def build_chain_base(tax: pd.DataFrame, overrides_path: str = "chain_overrides.csv") -> pd.DataFrame:
    """
    Build chain universe from chain_overrides.csv.
    Works even if tickers are NOT in taxonomy_auto.csv (fills metadata defaults).
    """
    # locate overrides
    p = Path(overrides_path)
    if not p.exists():
        p = _here() / overrides_path
    if not p.exists():
        return pd.DataFrame(columns=["ticker", "commodity_link", "value_chain_stage", "name", "sector", "subsector", "region"])

    o = read_csv_flexible(p)
    if o.empty:
        return pd.DataFrame(columns=["ticker", "commodity_link", "value_chain_stage", "name", "sector", "subsector", "region"])

    required = {"ticker", "commodity_link", "value_chain_stage"}
    if not required.issubset(set(o.columns)):
        st.error(f"chain_overrides.csv must contain columns {sorted(required)}. Found: {list(o.columns)}")
        st.stop()

    o["raw_ticker"] = o["ticker"].astype(str).str.strip()
    o["ticker"] = norm_ticker_series(o["ticker"])
    if "yf_ticker" in o.columns:
        o["yf_ticker"] = o["yf_ticker"].astype(str).str.strip()
    else:
        o["yf_ticker"] = o["raw_ticker"].apply(lambda x: x.replace("-", ".") if ("-" in x and "." not in x) else x)
    for col in ["name", "region", "sector", "subsector"]:
        if col in o.columns:
            o[col] = o[col].astype(str).str.strip()
    o["commodity_link"] = o["commodity_link"].astype(str).str.strip()
    o["value_chain_stage"] = o["value_chain_stage"].astype(str).str.strip()

    # left join taxonomy for metadata if available
    t = tax.copy()
    t["ticker"] = norm_ticker_series(t["ticker"])

    base = o.merge(t, on="ticker", how="left", suffixes=("", "_t"))

    # ensure metadata columns
    for col in ["name", "sector", "subsector", "region"]:
        if col not in base.columns:
            base[col] = ""
        base[col] = base[col].fillna("")

    # Fill safe defaults
    base["name"] = base["name"].replace("", np.nan).fillna(base["ticker"])
    base["sector"] = base["sector"].replace("", np.nan).fillna("Unknown")
    base["subsector"] = base["subsector"].replace("", np.nan).fillna("Unknown")
    base["region"] = base["region"].replace("", np.nan).fillna("Global")

    # Simple heuristic: map commodity to sector if taxonomy missing
    is_gold = base["commodity_link"].str.upper().eq("GOLD")
    is_oil = base["commodity_link"].str.upper().eq("OIL")
    base.loc[is_gold & (base["sector"] == "Unknown"), "sector"] = "Materials"
    base.loc[is_gold & (base["subsector"] == "Unknown"), "subsector"] = "Metals & Mining"
    base.loc[is_oil & (base["sector"] == "Unknown"), "sector"] = "Energy"
    base.loc[is_oil & (base["subsector"] == "Unknown"), "subsector"] = "Oil & Gas"

    # keep ticker variants for yfinance lookups
    return base


def ensure_scores(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "ticker" in out.columns:
        out["ticker"] = norm_ticker_series(out["ticker"])

    if "cyclescore" not in out.columns:
        out["cyclescore"] = 50.0
    if "confluencescore" not in out.columns:
        out["confluencescore"] = 50.0
    if "bias" not in out.columns:
        out["bias"] = "Neutral"
    if "next_window" not in out.columns:
        out["next_window"] = "TBD"

    out["cyclescore"] = pd.to_numeric(out["cyclescore"], errors="coerce").fillna(50.0)
    out["confluencescore"] = pd.to_numeric(out["confluencescore"], errors="coerce").fillna(50.0)
    out["bias"] = out["bias"].fillna("Neutral")
    out["next_window"] = out["next_window"].fillna("TBD")

    if "name" not in out.columns:
        out["name"] = out.get("ticker", "")
    return out


# =============================================================================
# Prices + Score (MVP)
# =============================================================================
@st.cache_data(ttl=60 * 5, show_spinner=False)
def fetch_prices(
    ticker: str,
    region: str | None = None,
    period: str = "2y",
    interval: str = "1d",
    force_refresh: bool = False,
) -> pd.DataFrame:
    yf_tk = resolve_yf_ticker(ticker, region)
    if not yf_tk:
        return pd.DataFrame()

    key = _cache_key(yf_tk, period, interval)
    parq, csvp = _cache_paths(key)

    if not force_refresh and (_is_fresh(parq, CACHE_CFG.ttl_seconds) or _is_fresh(csvp, CACHE_CFG.ttl_seconds)):
        dfc = _read_cached(parq, csvp)
        if dfc is not None and not dfc.empty:
            dfc.columns = [c.lower() if isinstance(c, str) else c for c in dfc.columns]
            return dfc

    df = yf.download(yf_tk, period=period, interval=interval, auto_adjust=True, progress=False)
    if df is None or df.empty:
        dfc = _read_cached(parq, csvp)
        if dfc is not None and not dfc.empty:
            dfc.columns = [c.lower() if isinstance(c, str) else c for c in dfc.columns]
            return dfc
        return pd.DataFrame()

    df = df.reset_index()
    df.columns = [c.lower() if isinstance(c, str) else c for c in df.columns]
    _write_cached(df, parq, csvp)
    return df


def fetch_prices_with_fallback(ticker: str) -> pd.DataFrame:
    """Try primary ticker and known fallback Yahoo symbols."""
    candidates = [ticker]
    base = str(ticker).strip().upper().replace(".", "-")
    candidates.extend(ALT_YF_TICKERS.get(base, []))
    for tk in candidates:
        df = fetch_prices(tk)
        if df is not None and not df.empty:
            return df
    return pd.DataFrame()


def compute_simple_score(px: pd.DataFrame) -> tuple[float, str]:
    """
    cyclescore-ish 0-100 + bias.
    Simple trend/momentum/risk blend.
    """
    if px is None or px.empty or "close" not in px.columns:
        return 50.0, "Neutral"

    close = px["close"].astype(float).dropna()
    if len(close) < 80:
        return 50.0, "Neutral"

    r = close.pct_change().dropna()
    vol = float(r.tail(60).std())

    ma20 = float(close.rolling(20).mean().iloc[-1])
    ma60 = float(close.rolling(60).mean().iloc[-1])
    last = float(close.iloc[-1])

    mom20 = float((last / close.iloc[-21]) - 1.0) if len(close) > 21 else 0.0
    mom60 = float((last / close.iloc[-61]) - 1.0) if len(close) > 61 else 0.0

    peak60 = float(close.tail(60).max())
    dd60 = (last / peak60) - 1.0 if peak60 > 0 else 0.0

    if last > ma20 > ma60:
        bias = "Bull"
    elif last < ma20 < ma60:
        bias = "Bear"
    else:
        bias = "Neutral"

    trend = 0.0
    if last > ma60:
        trend += 20.0
    if ma20 > ma60:
        trend += 20.0

    mom = 20.0 + 10.0 * (mom20 / 0.05) + 10.0 * (mom60 / 0.10)
    mom = float(np.clip(mom, 0.0, 40.0))

    risk = 20.0
    risk -= 10.0 * (vol / 0.02)
    risk -= 10.0 * (abs(dd60) / 0.10)
    risk = float(np.clip(risk, 0.0, 20.0))

    score = float(np.clip(trend + mom + risk, 0.0, 100.0))
    return score, bias


@st.cache_data(ttl=SCORES_TTL, show_spinner=False)
def compute_chain_scores(tickers: list[str]) -> pd.DataFrame:
    rows = []
    for tk in tickers:
        px = fetch_prices(tk)
        score, bias = compute_simple_score(px)
        rows.append(
            {
                "ticker": tk,
                "cyclescore": score,
                "confluencescore": score,  # placeholder for now
                "bias": bias,
                "next_window": "TBD",
            }
        )
    return pd.DataFrame(rows)


def _to_window_str(center_date: pd.Timestamp, width_days: int) -> str:
    if pd.isna(center_date):
        return "N/A"
    a = (center_date - pd.Timedelta(days=width_days)).date()
    b = (center_date + pd.Timedelta(days=width_days)).date()
    return f"{a} \u2192 {b}"


def _horizon_to_params(horizon: str) -> tuple[int, int, int]:
    h = (horizon or "26w").strip()
    if h == "15d":
        return (3, 12, 1)
    if h == "39m":
        return (30, 120, 7)
    return (10, 60, 3)


def estimate_dominant_cycle_len(px: pd.DataFrame, min_lag=10, max_lag=60) -> int | None:
    if px is None or px.empty or "close" not in px.columns:
        return None
    close = px["close"].astype(float).dropna()
    if len(close) < (max_lag + 30):
        return None

    r = close.pct_change().dropna()
    if len(r) < (max_lag + 10):
        return None

    best_lag = None
    best_val = -1e9
    for lag in range(min_lag, max_lag + 1):
        v = r.autocorr(lag=lag)
        if pd.isna(v):
            continue
        if v > best_val:
            best_val = float(v)
            best_lag = lag

    if best_lag is None or best_val < 0.05:
        return None
    return int(best_lag)


def compute_next_window(px: pd.DataFrame, horizon: str) -> str:
    if px is None or px.empty or "close" not in px.columns or "date" not in px.columns:
        return "N/A"

    min_lag, max_lag, halfw = _horizon_to_params(horizon)

    dfp = px.copy()
    dfp["date"] = pd.to_datetime(dfp["date"], errors="coerce")
    dfp = dfp.dropna(subset=["date"])
    dfp = dfp.sort_values("date")

    close = dfp["close"].astype(float).dropna()
    if len(close) < (max_lag + 30):
        return "N/A"

    cycle_len = estimate_dominant_cycle_len(dfp, min_lag=min_lag, max_lag=max_lag)
    if cycle_len is None:
        cycle_len = 8 if horizon == "15d" else (28 if horizon == "26w" else 90)

    lookback = 40 if horizon == "15d" else (80 if horizon == "26w" else 140)
    tail = dfp.tail(lookback).copy()
    if tail.empty:
        return "N/A"

    i_max = tail["close"].astype(float).idxmax()
    i_min = tail["close"].astype(float).idxmin()

    d_max = pd.to_datetime(tail.loc[i_max, "date"])
    d_min = pd.to_datetime(tail.loc[i_min, "date"])
    anchor = d_max if d_max >= d_min else d_min

    center = anchor + pd.Timedelta(days=int(cycle_len))
    return _to_window_str(center, halfw)


@st.cache_data(ttl=60 * 30, show_spinner=False)
def compute_hybrid_scores(rows: list[dict], horizon: str, force_refresh: bool = False) -> pd.DataFrame:
    out = []
    now = datetime.now()

    for r in rows:
        tk = r.get("ticker")
        region = r.get("region", "")
        commodity = r.get("commodity_link", "")
        yf_tk = r.get("yf_ticker") or tk

        px = fetch_prices(yf_tk, region=region, period="2y", interval="1d", force_refresh=force_refresh)
        price_comp, bias = compute_price_component(px)

        cyc_season = seasonal_cycle_score(commodity, now)
        cyc_proxy = cycle_proxy_from_price(px)
        cycle_comp = 0.5 * cyc_season + 0.5 * cyc_proxy

        confluence = 0.6 * cycle_comp + 0.4 * price_comp

        out.append(
            {
                "ticker": str(tk).strip().upper().replace(".", "-"),
                "cycle_component": float(cycle_comp),
                "price_component": float(price_comp),
                "cyclescore": float(cycle_comp),
                "confluencescore": float(confluence),
                "bias": bias,
                "next_window": next_windows(now, horizon),
            }
        )

    return pd.DataFrame(out)


def load_scores_csv(path: str = "scores.csv") -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        return pd.DataFrame(columns=["ticker", "cyclescore", "confluencescore", "bias", "next_window"])
    s = pd.read_csv(p)
    if "ticker" in s.columns:
        s["ticker"] = norm_ticker_series(s["ticker"])
    return s


# =============================================================================
# Main load
# =============================================================================
tax_path = pick_existing("taxonomy_auto.csv", "taxonomy.csv")
tax = load_taxonomy(tax_path)

# Bring chain fields back if taxonomy_auto lacks them
tax = seed_chains_from_taxonomy_csv(tax, "taxonomy.csv")

chain_base = build_chain_base(tax, "chain_overrides.csv")
scores = load_scores_csv("scores.csv")

# Debug header (compact)
st.caption(f"Using taxonomy file: {tax_path}")
st.caption(f"Tax tickers: {len(tax)} | Chain rows: {len(chain_base)} | Updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")


# =============================================================================
# Sidebar (leave as is)
# =============================================================================
st.sidebar.title("Navigator")
mode = st.sidebar.radio("Mode", ["Value Chain", "Sector"], index=0, key="mode_radio")

if mode == "Value Chain":
    df_work = chain_base.copy()
    df_work["commodity_link"] = df_work["commodity_link"].astype(str).str.strip()
    df_work["value_chain_stage"] = df_work["value_chain_stage"].astype(str).str.strip()

    commodities = sorted([c for c in df_work["commodity_link"].dropna().unique().tolist() if c != ""])
    if not commodities:
        st.error("No value-chain mappings found. Add chain_overrides.csv with columns: ticker, commodity_link, value_chain_stage.")
        st.stop()

    sel_commodity = st.sidebar.selectbox("Commodity", commodities, key="vc_commodity")

    stages_order = ["Upstream", "Midstream", "Downstream"]
    available_stages = [
        s for s in stages_order
        if s in df_work[df_work["commodity_link"] == sel_commodity]["value_chain_stage"].unique()
    ]
    if not available_stages:
        available_stages = stages_order  # fallback

    sel_stage = st.sidebar.radio("Value Chain Stage", available_stages, index=0, key="vc_stage")

else:
    df_sector = tax.copy()
    df_sector = ensure_scores(df_sector)  # ensures required cols exist (will be filled by live scores later)

    sectors = sorted([s for s in df_sector["sector"].dropna().unique().tolist() if str(s).strip() != ""])
    if not sectors:
        sectors = ["Unknown"]

    sel_sector = st.sidebar.selectbox("Sector", sectors, key="sec_sector")

    subsectors = sorted(
        df_sector[df_sector["sector"] == sel_sector]["subsector"].dropna().unique().tolist()
    )
    sel_subsector = st.sidebar.selectbox("Industry / Subsector", ["All"] + subsectors, key="sec_subsector")

st.sidebar.divider()


# =============================================================================
# Top bar
# =============================================================================
c1, c2, c3, c4, c5 = st.columns([1.2, 1, 1, 1, 1.2])

with c1:
    st.markdown("### Cycle MVP Dashboard")

with c2:
    universe = st.selectbox("Universe", ["Custom", "SPX", "NDX", "R2K", "Nordic"], index=0, key="universe")

with c3:
    regime = st.selectbox("Regime filter", ["Auto", "Bull", "Bear", "Neutral"], index=0, key="regime")

with c4:
    horizon = st.selectbox("Horizon", ["1–5d", "2–6w", "3–9m"], index=1, key="horizon")

with c5:
    show_leaders_only = st.checkbox("Show leaders only", value=False, key="leaders_only")

st.caption(f"Cache: {cache_stats()}")
force_refresh = st.button("Force refresh price cache (selected view)")
if st.button("Clear ALL cached prices"):
    for f in CACHE_DIR.glob("*"):
        try:
            f.unlink()
        except Exception:
            pass
    st.success("Cache cleared.")

st.divider()


# =============================================================================
# Views
# =============================================================================
def _rank_table(view: pd.DataFrame, title: str):
    view = ensure_scores(view)
    view = view.sort_values(["cyclescore", "confluencescore"], ascending=[False, False])

    show_cols = [
        "ticker", "name", "sector", "subsector", "value_chain_stage", "region",
        "cyclescore", "cycle_component", "price_component",
        "confluencescore", "bias", "next_window"
    ]
    show_cols = [c for c in show_cols if c in view.columns]

    st.subheader(title)
    if view.empty:
        st.warning("No tickers in this selection.")
        return

    st.dataframe(view[show_cols].head(300), use_container_width=True, hide_index=True)


if mode == "Value Chain":
    df_work = build_chain_base(tax, "chain_overrides.csv")
    df_work = dedupe_by_ticker(df_work)

    dfc = df_work[df_work["commodity_link"].astype(str).str.strip() == sel_commodity].copy()
    dfc = dedupe_by_ticker(dfc)

    base_cols = ["ticker", "region", "commodity_link", "value_chain_stage", "yf_ticker"]
    score_rows = dfc[[c for c in base_cols if c in dfc.columns]].to_dict("records")
    sc_all = compute_hybrid_scores(score_rows, horizon=horizon, force_refresh=force_refresh)
    dfc = dfc.merge(sc_all, on="ticker", how="left")
    dfc = dedupe_by_ticker(dfc)

    def stage_stats(stage: str):
        tmp = dfc[dfc["value_chain_stage"].astype(str).str.strip() == stage].copy()
        if tmp.empty:
            return {"n": 0, "med": None, "top": []}
        med = float(tmp["confluencescore"].median())
        top = tmp.sort_values("confluencescore", ascending=False).head(3)["ticker"].tolist()
        return {"n": len(tmp), "med": med, "top": top}

    up = stage_stats("Upstream")
    mid = stage_stats("Midstream")
    down = stage_stats("Downstream")

    st.write(f"Upstream: {up['n']} | median {up['med']}")
    st.write(f"Midstream: {mid['n']} | median {mid['med']}")
    st.write(f"Downstream: {down['n']} | median {down['med']}")
    st.write(f"Top Upstream: {up['top']}")
    st.write(f"Top Midstream: {mid['top']}")
    st.write(f"Top Downstream: {down['top']}")

    if up["med"] is not None and down["med"] is not None:
        lead_spread = up["med"] - down["med"]
        st.info(f"LeadSpread (Upstream − Downstream): {lead_spread:+.1f} (positive = early-cycle / upstream leading)")

    view = dfc[dfc["value_chain_stage"].astype(str).str.strip() == sel_stage].copy()
    view = dedupe_by_ticker(view)

    if show_leaders_only and not view.empty:
        view = view[view["confluencescore"] >= view["confluencescore"].quantile(0.75)]

    st.markdown(f"## Ranked List — {sel_stage} ({sel_commodity})")
    show_cols = [
        "ticker", "name", "sector", "subsector", "value_chain_stage", "region",
        "cyclescore", "cycle_component", "price_component", "confluencescore", "bias", "next_window"
    ]
    show_cols = [c for c in show_cols if c in view.columns]
    st.dataframe(
        view.sort_values("confluencescore", ascending=False)[show_cols].head(300),
        use_container_width=True,
        hide_index=True,
    )

else:
    view = tax.copy()
    view = view[view["sector"] == sel_sector].copy()
    if sel_subsector != "All":
        view = view[view["subsector"] == sel_subsector].copy()

    view = dedupe_by_ticker(view)
    score_rows_df = view.copy()
    if "commodity_link" not in score_rows_df.columns:
        score_rows_df["commodity_link"] = ""
    if "value_chain_stage" not in score_rows_df.columns:
        score_rows_df["value_chain_stage"] = ""
    base_cols = ["ticker", "region", "commodity_link", "value_chain_stage", "yf_ticker"]
    score_rows = score_rows_df[[c for c in base_cols if c in score_rows_df.columns]].to_dict("records")
    sc = compute_hybrid_scores(score_rows, horizon=horizon, force_refresh=force_refresh)
    view = view.merge(sc, on="ticker", how="left")
    view = dedupe_by_ticker(view)

    st.info(
        f"Sector: {sel_sector} | "
        f"Tickers: {len(view)} | "
        f"Median CycleScore: {round(float(view['confluencescore'].median()) if len(view) else 50.0, 2)}"
    )

    if show_leaders_only and not view.empty:
        view = view[view["confluencescore"] >= view["confluencescore"].quantile(0.75)]

    st.dataframe(
        view.sort_values("confluencescore", ascending=False)[
            ["ticker", "name", "sector", "subsector", "region", "cyclescore", "price_component", "confluencescore", "bias", "next_window"]
        ].head(300),
        use_container_width=True,
        hide_index=True,
    )