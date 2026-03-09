"""
Enhancement module for adding advanced metrics to ticker scores:
- Regime detection (SPX/VIX/HYG/TLT)
- Astro cluster (global astro heat)
- TF confluence (daily vs weekly phase alignment)
- Vol/liquidity (ATR%, volume, tradeable flag)
- Option profile classification
- Cycle triad (numerology patterns)
"""
from __future__ import annotations
import numpy as np
import pandas as pd


# ─────────────────────────────────────────────────────────────
#  Regime-detektor (SPX / VIX / HYG / TLT)
# ─────────────────────────────────────────────────────────────

def compute_regime(spx: pd.DataFrame,
                   vix: pd.DataFrame,
                   hyg: pd.DataFrame,
                   tlt: pd.DataFrame) -> dict:
    """
    Compute global risk regime based on market indicators.
    
    Args:
        spx, vix, hyg, tlt: DataFrame with columns ['date','close']
    
    Returns:
        dict with Regime (RiskOn/RiskOff/Neutral), RegimeScore, RegimeScale
    """
    def last(df):
        if df.empty or "close" not in df.columns:
            return np.nan
        return float(df["close"].iloc[-1])

    def ma(df, days):
        if df.empty or "close" not in df.columns or len(df) < days:
            return np.nan
        return float(df["close"].tail(days).mean())

    spx_last = last(spx)
    spx_ma50 = ma(spx, 50)
    spx_ma200 = ma(spx, 200)

    vix_last = last(vix)
    vix_ma50 = ma(vix, 50)

    hyg_last = last(hyg)
    hyg_ma50 = ma(hyg, 50)

    tlt_last = last(tlt)
    tlt_ma50 = ma(tlt, 50)

    score = 0.0

    # SPX trend
    if pd.notna(spx_last) and pd.notna(spx_ma50) and pd.notna(spx_ma200):
        if spx_last > spx_ma50 > spx_ma200:
            score += 2
        elif spx_last > spx_ma200:
            score += 1
        else:
            score -= 1

    # Volatilitet
    if pd.notna(vix_last) and pd.notna(vix_ma50):
        if vix_last < 15 and vix_last < vix_ma50:
            score += 2
        elif vix_last < 25:
            score += 0
        else:
            score -= 2

    # Credit (risk appetite)
    if pd.notna(hyg_last) and pd.notna(hyg_ma50):
        if hyg_last > hyg_ma50:
            score += 1
        else:
            score -= 1

    # Rates (enkelt)
    if pd.notna(tlt_last) and pd.notna(tlt_ma50):
        if tlt_last < tlt_ma50:
            score -= 1

    score = max(-5, min(5, score))

    if score >= 2:
        regime = "RiskOn"
    elif score <= -2:
        regime = "RiskOff"
    else:
        regime = "Neutral"

    if regime == "RiskOn":
        scale = 1.10
    elif regime == "RiskOff":
        scale = 0.80
    else:
        scale = 1.00

    return {
        "Regime": regime,
        "RegimeScore": score,
        "RegimeScale": scale,
    }


# ─────────────────────────────────────────────────────────────
#  Astro-cluster (global astro-heat)
# ─────────────────────────────────────────────────────────────

def build_astro_cluster(astro_all: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate astro events across all tickers to compute global astro heat.
    
    Args:
        astro_all: DataFrame with ['ticker','date','bull_score','bear_score','astro_score','astro_bias']
    
    Returns:
        DataFrame per date with astro_global metric
    """
    if astro_all.empty:
        return pd.DataFrame(columns=["date", "astro_global"])

    df = astro_all.copy()
    df["date"] = pd.to_datetime(df["date"])

    df["bull_flag"] = (df["bull_score"] > df["bear_score"]).astype(int)
    df["bear_flag"] = (df["bear_score"] > df["bull_score"]).astype(int)

    cluster = (
        df.groupby("date")
          .agg(
              n_tickers=("ticker", "nunique"),
              n_bull=("bull_flag", "sum"),
              n_bear=("bear_flag", "sum"),
              mean_astro=("astro_score", "mean"),
          )
          .reset_index()
    )

    cluster["bull_intensity"] = cluster["n_bull"] / cluster["n_tickers"]
    cluster["bear_intensity"] = cluster["n_bear"] / cluster["n_tickers"]
    cluster["astro_global"] = cluster["bull_intensity"] - cluster["bear_intensity"]

    return cluster


# ─────────────────────────────────────────────────────────────
#  Weekly/Daily TF-konfluens
# ─────────────────────────────────────────────────────────────

def resample_to_weekly(price_df: pd.DataFrame) -> pd.DataFrame:
    """Convert daily price data to weekly (Friday close)."""
    df = price_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date").sort_index()
    w = df["close"].resample("W-FRI").last().dropna().reset_index()
    w.columns = ["date", "close"]
    return w


def compute_tf_confluence(price_df: pd.DataFrame,
                          classify_phase_func) -> dict:
    """
    Compare daily vs weekly phase to detect confluence.
    
    Args:
        price_df: DataFrame with ['date','close']
        classify_phase_func: Function that returns {'PhaseLabel': 'Bottom/Mid/ATH', ...}
    
    Returns:
        dict with DailyPhase, WeeklyPhase, TFConfluence
    """
    if price_df.empty or len(price_df) < 50:
        return {
            "DailyPhase": "Unknown",
            "WeeklyPhase": "Unknown",
            "TFConfluence": "Unknown",
        }

    try:
        daily_phase = classify_phase_func(price_df)
        weekly_df = resample_to_weekly(price_df)
        
        if weekly_df.empty or len(weekly_df) < 10:
            return {
                "DailyPhase": daily_phase.get("PhaseLabel", "Unknown"),
                "WeeklyPhase": "Unknown",
                "TFConfluence": "Unknown",
            }
        
        weekly_phase = classify_phase_func(weekly_df)

        d = daily_phase.get("PhaseLabel", "Unknown")
        w = weekly_phase.get("PhaseLabel", "Unknown")

        if w == "Bottom" and d == "Bottom":
            tag = "Prime Long"
        elif w == "ATH" and d == "ATH":
            tag = "Prime Short"
        elif w == "Bottom" and d == "Mid":
            tag = "Accumulation"
        elif w == "ATH" and d == "Mid":
            tag = "Distribution"
        else:
            tag = "Mixed"

        return {
            "DailyPhase": d,
            "WeeklyPhase": w,
            "TFConfluence": tag,
        }
    except Exception:
        return {
            "DailyPhase": "Unknown",
            "WeeklyPhase": "Unknown",
            "TFConfluence": "Unknown",
        }


# ─────────────────────────────────────────────────────────────
#  Volatilitet / likviditet
# ─────────────────────────────────────────────────────────────

def compute_vol_liquidity(price_df: pd.DataFrame,
                          vol_df: pd.DataFrame,
                          atr_window: int = 20) -> dict:
    """
    Calculate ATR% and average volume to determine tradeability.
    
    Args:
        price_df: DataFrame with ['date','close']
        vol_df: DataFrame with ['date','volume']
        atr_window: Lookback period for ATR calculation
    
    Returns:
        dict with ATR_pct, AvgVolume, Tradeable
    """
    if price_df.empty or len(price_df) < atr_window:
        return {
            "ATR_pct": np.nan,
            "AvgVolume": np.nan,
            "Tradeable": False,
        }

    try:
        df = price_df.copy()
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date")
        close = df["close"]

        tr = close.diff().abs()
        atr = tr.rolling(atr_window).mean()
        atr_pct = float((atr / close).iloc[-1] * 100.0)

        if vol_df.empty:
            avg_vol = 0.0
        else:
            v = vol_df.copy().sort_values("date")["volume"]
            avg_vol = float(v.tail(atr_window).mean())

        tradeable = (avg_vol > 200_000) and (1.0 <= atr_pct <= 12.0)

        return {
            "ATR_pct": round(atr_pct, 2),
            "AvgVolume": round(avg_vol, 0),
            "Tradeable": tradeable,
        }
    except Exception:
        return {
            "ATR_pct": np.nan,
            "AvgVolume": np.nan,
            "Tradeable": False,
        }


# ─────────────────────────────────────────────────────────────
#  Option profile
# ─────────────────────────────────────────────────────────────

def classify_option_profile(phase_label: str,
                            investment_rating: str,
                            atr_pct: float) -> str:
    """
    Classify appropriate option strategy based on phase, rating, and volatility.
    
    Profiles:
      - LongCalls: Bottom phase + Strong Buy/Buy + moderate vol
      - CallSpreads: Bottom phase + high vol
      - CoveredCalls: Mid phase
      - PutSpreads: ATH phase + high vol
      - NoOptions: Default
    """
    if pd.isna(atr_pct) or atr_pct < 1.0:
        return "NoOptions"

    rating = investment_rating or ""

    if phase_label == "Bottom" and rating in ("Strong Buy", "Buy"):
        if atr_pct >= 6.0:
            return "CallSpreads"
        else:
            return "LongCalls"

    if phase_label == "Mid" and rating in ("Hold", "Buy"):
        return "CoveredCalls"

    if phase_label == "ATH" and rating in ("Avoid", "Strong Avoid"):
        if atr_pct >= 6.0:
            return "PutSpreads"
        else:
            return "NoOptions"

    return "NoOptions"


# ─────────────────────────────────────────────────────────────
#  Numerologi / cycle-triad
# ─────────────────────────────────────────────────────────────

def classify_cycle_triad(pivot_dates) -> str:
    """
    Detect cyclical patterns in pivot timing.
    
    Args:
        pivot_dates: List of pd.Timestamp (tops/bottoms in sequence)
    
    Returns:
        Triad pattern: '3-6-9', '4-8', '7-14', '9-18' or 'Unknown'
    """
    if not pivot_dates or len(pivot_dates) < 4:
        return "Unknown"

    try:
        ords = [pd.to_datetime(d).toordinal() for d in pivot_dates]
        diffs = np.diff(ords)
        mean_len = float(np.mean(diffs))

        triads = {
            "3-6-9": 3,
            "4-8": 4,
            "7-14": 7,
            "9-18": 9,
        }

        best = None
        best_err = 9999.0

        for name, base in triads.items():
            k = round(mean_len / base)
            if k <= 0:
                continue
            target = k * base
            err = abs(mean_len - target)
            if err < best_err:
                best_err = err
                best = name

        return best or "Unknown"
    except Exception:
        return "Unknown"


# ─────────────────────────────────────────────────────────────
#  Sector × Phase matrix builder
# ─────────────────────────────────────────────────────────────

def build_sector_phase_matrix(scores_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build heatmap showing count of tickers per sector × phase.
    
    Args:
        scores_df: DataFrame with 'Sector' and 'PhaseLabel' columns
    
    Returns:
        DataFrame with sectors as rows, phases as columns
    """
    if "Sector" not in scores_df.columns or "PhaseLabel" not in scores_df.columns:
        return pd.DataFrame()

    matrix = pd.crosstab(
        scores_df["Sector"],
        scores_df["PhaseLabel"],
        margins=False
    )

    # Ensure standard column order
    for phase in ["Bottom", "Mid", "ATH"]:
        if phase not in matrix.columns:
            matrix[phase] = 0

    matrix = matrix[["Bottom", "Mid", "ATH"]]
    matrix["Total"] = matrix.sum(axis=1)
    
    return matrix.sort_values("Total", ascending=False)


# ─────────────────────────────────────────────────────────────
#  Hoved-funksjon: enhance_scores
# ─────────────────────────────────────────────────────────────

def enhance_scores(
    scores_df: pd.DataFrame,
    price_map: dict,
    volume_map: dict,
    pivot_map: dict,
    astro_all: pd.DataFrame,
    spx_df: pd.DataFrame,
    vix_df: pd.DataFrame,
    hyg_df: pd.DataFrame,
    tlt_df: pd.DataFrame,
    classify_phase_func,
) -> pd.DataFrame:
    """
    Enhance base scores with advanced metrics.
    
    Args:
        scores_df: Base DataFrame with 'Ticker', 'PhaseLabel', 'InvestmentScore', 'InvestmentRating'
        price_map: {ticker: DataFrame['date','close']}
        volume_map: {ticker: DataFrame['date','volume']}
        pivot_map: {ticker: list[pd.Timestamp]}
        astro_all: DataFrame with all astro events for clustering
        spx_df, vix_df, hyg_df, tlt_df: Market indicator data with ['date','close']
        classify_phase_func: Function to classify phase from price data
    
    Returns:
        Enhanced DataFrame with additional columns:
        - Regime, RegimeScore, InvestmentScore_RegimeAdj
        - AstroGlobal
        - ATR_pct, AvgVolume, Tradeable
        - TFConfluence, TF_DailyPhase, TF_WeeklyPhase
        - CycleTriad
        - OptionProfile
    """
    df = scores_df.copy()

    # 1) Globalt regime
    try:
        reg = compute_regime(spx_df, vix_df, hyg_df, tlt_df)
        df["Regime"] = reg["Regime"]
        df["RegimeScore"] = reg["RegimeScore"]
        
        if "InvestmentScore" in df.columns:
            df["InvestmentScore_RegimeAdj"] = df["InvestmentScore"] * reg["RegimeScale"]
        else:
            df["InvestmentScore_RegimeAdj"] = np.nan
    except Exception as e:
        print(f"Warning: compute_regime failed: {e}")
        df["Regime"] = "Unknown"
        df["RegimeScore"] = 0.0
        df["InvestmentScore_RegimeAdj"] = df.get("InvestmentScore", np.nan)

    # 2) AstroGlobal (hvis du har astro_all)
    try:
        if astro_all is not None and not astro_all.empty:
            astro_cluster = build_astro_cluster(astro_all)
            if not astro_cluster.empty:
                astro_cluster = astro_cluster.sort_values("date")
                last_row = astro_cluster.iloc[-1]
                df["AstroGlobal"] = float(last_row["astro_global"])
            else:
                df["AstroGlobal"] = 0.0
        else:
            df["AstroGlobal"] = 0.0
    except Exception as e:
        print(f"Warning: build_astro_cluster failed: {e}")
        df["AstroGlobal"] = 0.0

    # 3) Per ticker: vol/liquidity, TF, options, triad
    df["ATR_pct"] = np.nan
    df["AvgVolume"] = np.nan
    df["Tradeable"] = False
    df["TFConfluence"] = "Unknown"
    df["TF_DailyPhase"] = ""
    df["TF_WeeklyPhase"] = ""
    df["CycleTriad"] = "Unknown"
    df["OptionProfile"] = "NoOptions"

    for ticker in df["Ticker"].unique():
        if ticker not in price_map:
            continue

        price_df = price_map[ticker]
        vol_df = volume_map.get(ticker, pd.DataFrame(columns=["date", "volume"]))
        pivots = pivot_map.get(ticker, [])

        # Vol / likviditet
        try:
            vl = compute_vol_liquidity(price_df, vol_df)
        except Exception:
            vl = {"ATR_pct": np.nan, "AvgVolume": np.nan, "Tradeable": False}

        # TF-konfluens
        try:
            tf = compute_tf_confluence(price_df, classify_phase_func)
        except Exception:
            tf = {"DailyPhase": "", "WeeklyPhase": "", "TFConfluence": "Unknown"}

        # Cycle-triad
        try:
            triad = classify_cycle_triad(pivots)
        except Exception:
            triad = "Unknown"

        mask = df["Ticker"] == ticker

        df.loc[mask, "ATR_pct"] = vl["ATR_pct"]
        df.loc[mask, "AvgVolume"] = vl["AvgVolume"]
        df.loc[mask, "Tradeable"] = vl["Tradeable"]
        df.loc[mask, "TFConfluence"] = tf["TFConfluence"]
        df.loc[mask, "TF_DailyPhase"] = tf["DailyPhase"]
        df.loc[mask, "TF_WeeklyPhase"] = tf["WeeklyPhase"]
        df.loc[mask, "CycleTriad"] = triad

        # Options-profil per rad
        try:
            for idx in df[mask].index:
                row = df.loc[idx]
                opt = classify_option_profile(
                    phase_label=row.get("PhaseLabel", ""),
                    investment_rating=row.get("InvestmentRating", ""),
                    atr_pct=float(row.get("ATR_pct", np.nan)) if pd.notna(row.get("ATR_pct", np.nan)) else 0.0,
                )
                df.loc[idx, "OptionProfile"] = opt
        except Exception:
            pass

    return df
