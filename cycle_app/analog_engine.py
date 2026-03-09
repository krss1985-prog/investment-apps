"""
Analog Engine v1: Best-match PERIOD finding based on price similarity.

Logikk:
  1. Build "fingerprint" from last L trading days (log-returns, trend, amplitude).
  2. Scan ENTIRE price history for similar L-day periods.
  3. Group matches by the YEAR they occurred.
  4. Score based on: correlation, amplitude, trend-match.
  5. Return active year (best match) + top 5 years.

Future v2: Add astro-matching on top of price.
"""

import numpy as np
import pandas as pd
from typing import Optional, Dict, Any


def find_best_analog_year(
    price_df: pd.DataFrame,
    today: Optional[pd.Timestamp] = None,
    lookback_days: int = 60,
    min_year: int = 1980,
    max_year: Optional[int] = None,
    doy_radius: int = 10,
) -> Dict[str, Any]:
    """
    Finn "best match"-periode (aktiv syklus) basert på prisanalog.

    Scan HELE historikken for perioder som matcher dagens "fingerprint".
    Grupper resultater etter ÅRET perioden oppstod i.

    Args:
        price_df: DataFrame med 'date' og 'close' kolonner.
        today: Referanse-dato (default: siste dato i data).
        lookback_days: Hvor mange børsdager bakover vi matcher (f.eks. 40-80).
        min_year: Eldste år å vurdere (default 1980).
        max_year: Nyeste år å vurdere (default: max i data).
        doy_radius: ±dager rundt 'today' sin day-of-year for seasonality filter (default 10).

    Returns:
        {
          "active_year": året med høyest score (eller None hvis ingen),
          "top_years": liste med topp 5 år (eller færre),
          "scores": DataFrame med en rad per år
        }
    """

    if price_df.empty:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    df = price_df.copy()
    if "date" not in df.columns:
        raise ValueError("price_df must contain a 'date' column")

    if not np.issubdtype(df["date"].dtype, np.datetime64):
        df["date"] = pd.to_datetime(df["date"])

    df = df.sort_values("date").reset_index(drop=True)

    # Sett 'today'
    if today is None:
        today = df["date"].iloc[-1]
    else:
        today = pd.to_datetime(today)

    # Filtrer bort fremtid
    df = df[df["date"] <= today].copy()
    df = df.sort_values("date").reset_index(drop=True)

    # Vi trenger minst lookback_days + litt slack
    if len(df) <= lookback_days + 5:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    # Sett year bounds
    data_min_year = int(df["date"].dt.year.min())
    data_max_year = int(df["date"].dt.year.max())
    min_year = max(min_year, data_min_year)
    if max_year is None:
        max_year = data_max_year

    # Bygg referanse-vektor
    df["log_close"] = np.log(df["close"].astype(float))
    df["ret"] = df["log_close"].diff()

    # Find today's index
    idx_today = (df["date"] == today).idxmax() if (df["date"] == today).any() else len(df) - 1

    if idx_today < lookback_days:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    ref_slice = df.iloc[idx_today - lookback_days + 1 : idx_today + 1]
    ref_ret = ref_slice["ret"].dropna().values

    if len(ref_ret) < 10:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    ref_trend = ref_slice["close"].iloc[-1] - ref_slice["close"].iloc[0]
    ref_trend_sign = np.sign(ref_trend)
    ref_amp = ref_slice["ret"].std() if ref_slice["ret"].std() > 0 else 1e-6

    today_doy = today.timetuple().tm_yday

    # Scoring weights
    w_corr = 1.0
    w_amp = 0.7
    w_trend = 0.5

    # Scan ENTIRE history for matching periods
    # Group by year
    best_per_year = {}
    
    current_year = int(today.year)

    for idx in range(lookback_days, len(df)):
        end_date = df.loc[idx, "date"]
        year = int(end_date.year)

        # Skip if outside year range OR if it's the current year (we're looking for historical analogs)
        if year < min_year or year > max_year or year == current_year:
            continue

        doy = end_date.timetuple().tm_yday

        # Seasonality filter: similar time of year?
        if abs(doy - today_doy) > doy_radius:
            continue

        # Get segment
        start_idx = idx - lookback_days + 1
        seg = df.iloc[start_idx : idx + 1]
        seg_ret = seg["ret"].dropna().values

        # Must have enough data
        if len(seg_ret) < len(ref_ret) * 0.85:
            continue

        # Vectors must be similar length
        if abs(len(seg_ret) - len(ref_ret)) > 3:
            continue

        # Correlation
        try:
            min_len = min(len(ref_ret), len(seg_ret))
            corr = np.corrcoef(ref_ret[-min_len:], seg_ret[-min_len:])[0, 1]
            if np.isnan(corr):
                corr = 0.0
        except Exception:
            continue

        # Amplitude mismatch
        seg_amp = seg["ret"].std() if seg["ret"].std() > 0 else 1e-6
        amp_ratio = seg_amp / ref_amp
        log_amp_diff = abs(np.log(amp_ratio))

        # Trend match
        seg_trend = seg["close"].iloc[-1] - seg["close"].iloc[0]
        seg_trend_sign = np.sign(seg_trend)
        trend_match = 1.0 if seg_trend_sign == ref_trend_sign else 0.0
        trend_miss = 1.0 - trend_match

        # Score
        score = (
            w_corr * corr
            - w_amp * log_amp_diff
            - w_trend * trend_miss
        )

        # Keep best match for this year
        if year not in best_per_year or score > best_per_year[year]["score"]:
            best_per_year[year] = {
                "score": float(score),
                "corr": float(corr),
                "amp_ratio": float(amp_ratio),
                "trend_match": float(trend_match),
                "end_date": end_date,
            }

    if not best_per_year:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    # Build results
    rows = []
    for year, data in best_per_year.items():
        rows.append({
            "year": year,
            "best_score": data["score"],
            "best_corr": data["corr"],
            "amp_ratio": data["amp_ratio"],
            "trend_match": data["trend_match"],
            "best_end_date": data["end_date"],
        })

    scores = pd.DataFrame(rows).sort_values("best_score", ascending=False).reset_index(drop=True)

    # Extract results
    active_year = int(scores.iloc[0]["year"])
    top_n = min(5, len(scores))
    top_years = scores["year"].iloc[:top_n].astype(int).tolist()

    return {
        "active_year": active_year,
        "top_years": top_years,
        "scores": scores,
    }


def classify_analog_quality(scores: pd.DataFrame) -> str:
    """
    Klassifiser kvaliteten på analog-match basert på score-gap mellom #1 og #2.

    Returns:
        "Strong": Gap > 0.2 eller høyt beste-score
        "Medium": Gap 0.1-0.2
        "Weak": Gap < 0.1 eller beste-score < 0.1
        "None": Ingen scores
    """
    if scores is None or scores.empty:
        return "None"

    if len(scores) == 1:
        return "Weak"

    s0 = scores["best_score"].iloc[0]

    if s0 < 0.1:
        return "Weak"

    if len(scores) >= 2:
        s1 = scores["best_score"].iloc[1]
        gap = s0 - s1

        if gap > 0.2:
            return "Strong"
        if gap > 0.1:
            return "Medium"

    return "Weak"


def build_analog_forecast_path(
    price_df: pd.DataFrame,
    scores: pd.DataFrame,
    active_year: Optional[int],
    forecast_days: int = 60,
) -> pd.DataFrame:
    """
    Bygg en analog forecast-path basert på active_year og scores.

    Tar best_end_date fra active_year i scores, og "spolar frem" i det året
    for å vise hva som happened historisk etter den dagen.

    Args:
        price_df: DataFrame med ['date', 'close']
        scores: DataFrame fra find_best_analog_year med kolonner ['year', 'best_end_date']
        active_year: Året å bruke for forecast
        forecast_days: Hvor mange dager frem i året å ta

    Returns:
        DataFrame med: analog_date, analog_year, analog_anchor_date, analog_price, analog_return
    """
    if active_year is None or scores is None or scores.empty:
        return pd.DataFrame()

    df = price_df.copy()
    if "date" not in df.columns:
        raise ValueError("price_df must contain a 'date' column")

    if not np.issubdtype(df["date"].dtype, np.datetime64):
        df["date"] = pd.to_datetime(df["date"])

    df = df.sort_values("date").reset_index(drop=True)

    # Finn raden for aktivt år i scores
    row = scores.loc[scores["year"] == active_year]
    if row.empty:
        return pd.DataFrame()

    best_end_date = pd.to_datetime(row["best_end_date"].iloc[0])

    # Filtrer ut året
    df_year = df[df["date"].dt.year == active_year].copy()
    if df_year.empty:
        return pd.DataFrame()

    df_year = df_year.sort_values("date").reset_index(drop=True)

    # Finn index for best_end_date i det året
    idx_anchor = (df_year["date"] == best_end_date).idxmax() if (df_year["date"] == best_end_date).any() else 0

    # Forward vindu (inkluderer anchor + forecast_days frem)
    end_idx = min(idx_anchor + forecast_days, len(df_year) - 1)
    seg = df_year.iloc[idx_anchor : end_idx + 1].copy()

    if seg.empty:
        return pd.DataFrame()

    anchor_price = float(seg["close"].iloc[0])
    seg["analog_year"] = int(active_year)
    seg["analog_anchor_date"] = best_end_date
    seg["analog_price"] = seg["close"].astype(float)
    seg["analog_return"] = (seg["analog_price"] / anchor_price - 1.0) * 100.0
    seg = seg.rename(columns={"date": "analog_date"})

    return seg[["analog_date", "analog_year", "analog_anchor_date", "analog_price", "analog_return"]]


def _extract_feature_vector(
    df: pd.DataFrame,
    date: pd.Timestamp,
    feature_cols: Optional[list] = None,
) -> Optional[np.ndarray]:
    """
    Hent feature-vektor for gitt dato fra astro_features_df.

    Args:
        df: DataFrame med 'date' kolonne + numeriske feature-kolonner
        date: Datoen å hente features for
        feature_cols: Listor kolonner (None = alle numeriske unntatt 'date')

    Returns:
        np.ndarray av features, eller None hvis dato mangler
    """
    if "date" not in df.columns:
        raise ValueError("df must contain a 'date' column")

    tmp = df.copy()
    if not np.issubdtype(tmp["date"].dtype, np.datetime64):
        tmp["date"] = pd.to_datetime(tmp["date"])

    row = tmp[tmp["date"] == pd.to_datetime(date)]
    if row.empty:
        return None

    if feature_cols is None:
        cols = [c for c in tmp.columns if c != "date" and np.issubdtype(tmp[c].dtype, np.number)]
    else:
        cols = [c for c in feature_cols if c in tmp.columns]

    if not cols:
        return None

    vec = row.iloc[0][cols].astype(float).values
    return vec if not np.isnan(vec).any() else None


def _cosine_similarity(a: Optional[np.ndarray], b: Optional[np.ndarray]) -> float:
    """
    Beregn cosine similarity mellom to feature-vektorer.

    Returns:
        Float mellom -1 og 1, eller 0 hvis vektorer er None/mismatched
    """
    if a is None or b is None:
        return 0.0
    if a.shape != b.shape:
        return 0.0
    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def find_best_analog_year_with_astro(
    price_df: pd.DataFrame,
    astro_features_df: pd.DataFrame,
    today: Optional[pd.Timestamp] = None,
    lookback_days: int = 60,
    min_year: int = 1980,
    max_year: Optional[int] = None,
    doy_radius: int = 10,
    astro_feature_cols: Optional[list] = None,
    w_price: float = 0.7,
    w_astro: float = 0.3,
) -> Dict[str, Any]:
    """
    Finn best-match år kombinert pris + astro.

    Bruker samme pris-matching som find_best_analog_year, men legger på
    astro-feature matching via cosine similarity.

    Args:
        price_df: ['date', 'close']
        astro_features_df: ['date'] + numeriske feature-kolonner
        today: Referanse-dato (default: siste i price_df)
        lookback_days: Lookback window (default 60)
        min_year/max_year: År-range
        doy_radius: DOY-filter (default 10)
        astro_feature_cols: Liste av kolonner fra astro_features_df (None = alle numeriske)
        w_price: Vekt på pris-score (default 0.7)
        w_astro: Vekt på astro-score (default 0.3)

    Returns:
        {
          "active_year": int,
          "top_years": list[int],
          "scores": DataFrame med ['year', 'best_score', 'best_score_price',
                                  'best_score_astro', 'best_corr', 'amp_ratio',
                                  'trend_match', 'best_end_date']
        }
    """

    if price_df.empty:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    df = price_df.copy()
    if "date" not in df.columns:
        raise ValueError("price_df must contain a 'date' column")

    if not np.issubdtype(df["date"].dtype, np.datetime64):
        df["date"] = pd.to_datetime(df["date"])

    df = df.sort_values("date").reset_index(drop=True)

    if today is None:
        today = df["date"].iloc[-1]
    else:
        today = pd.to_datetime(today)

    df = df[df["date"] <= today].copy()
    df = df.sort_values("date").reset_index(drop=True)

    if len(df) <= lookback_days + 5:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    if max_year is None:
        max_year = int(df["date"].dt.year.max())

    df["log_close"] = np.log(df["close"].astype(float))
    df["ret"] = df["log_close"].diff()

    idx_today = (df["date"] == today).idxmax() if (df["date"] == today).any() else len(df) - 1

    if idx_today < lookback_days:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    ref_slice = df.iloc[idx_today - lookback_days + 1 : idx_today + 1]
    ref_ret = ref_slice["ret"].dropna().values

    if len(ref_ret) < 10:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    ref_trend = ref_slice["close"].iloc[-1] - ref_slice["close"].iloc[0]
    ref_trend_sign = np.sign(ref_trend)
    ref_amp = ref_slice["ret"].std() if ref_slice["ret"].std() > 0 else 1e-6

    today_doy = today.timetuple().tm_yday

    # Astro feature-vektor for "nå"
    astro_now_vec = _extract_feature_vector(astro_features_df, today, astro_feature_cols)

    # Pris-vekter (samme som v1)
    w_corr = 1.0
    w_amp = 0.7
    w_trend = 0.5

    current_year = int(today.year)

    # Scan ENTIRE history for matching periods, then group by year
    # (samme logikk som v1, men med astro matching lagt til)
    best_per_year = {}

    for idx in range(lookback_days, len(df)):
        end_date = df.loc[idx, "date"]
        year = int(end_date.year)

        # Skip if outside year range OR if it's the current year
        if year < min_year or year > max_year or year == current_year:
            continue

        doy = end_date.timetuple().tm_yday

        # Seasonality filter: similar time of year?
        if abs(doy - today_doy) > doy_radius:
            continue

        # Get segment
        start_idx = idx - lookback_days + 1
        seg = df.iloc[start_idx : idx + 1]
        seg_ret = seg["ret"].dropna().values

        # Must have enough data
        if len(seg_ret) < len(ref_ret) * 0.85:
            continue

        # Vectors must be similar length
        if abs(len(seg_ret) - len(ref_ret)) > 3:
            continue

        # Pris-del
        try:
            min_len = min(len(ref_ret), len(seg_ret))
            corr = np.corrcoef(ref_ret[-min_len:], seg_ret[-min_len:])[0, 1]
            if np.isnan(corr):
                corr = 0.0
        except Exception:
            continue

        seg_amp = seg["ret"].std() if seg["ret"].std() > 0 else 1e-6
        amp_ratio = seg_amp / ref_amp
        log_amp_diff = abs(np.log(amp_ratio))

        seg_trend = seg["close"].iloc[-1] - seg["close"].iloc[0]
        seg_trend_sign = np.sign(seg_trend)
        trend_match = 1.0 if seg_trend_sign == ref_trend_sign else 0.0
        trend_miss = 1.0 - trend_match

        price_score = (
            w_corr * corr
            - w_amp * log_amp_diff
            - w_trend * trend_miss
        )

        # Astro-del
        astro_seg_vec = _extract_feature_vector(astro_features_df, end_date, astro_feature_cols)
        astro_sim = _cosine_similarity(astro_now_vec, astro_seg_vec)

        # Kombinert score
        total_score = w_price * price_score + w_astro * astro_sim

        # Keep best match for this year
        if year not in best_per_year or total_score > best_per_year[year]["score"]:
            best_per_year[year] = {
                "score": float(total_score),
                "price_score": float(price_score),
                "astro_score": float(astro_sim),
                "corr": float(corr),
                "amp_ratio": float(amp_ratio),
                "trend_match": float(trend_match),
                "end_date": end_date,
            }

    if not best_per_year:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    # Build results
    rows = []
    for year, data in best_per_year.items():
        rows.append(
            {
                "year": year,
                "best_score": data["score"],
                "best_score_price": data["price_score"],
                "best_score_astro": data["astro_score"],
                "best_corr": data["corr"],
                "amp_ratio": data["amp_ratio"],
                "trend_match": data["trend_match"],
                "best_end_date": data["end_date"],
            }
        )

    if not rows:
        return {"active_year": None, "top_years": [], "scores": pd.DataFrame()}

    scores = pd.DataFrame(rows).sort_values("best_score", ascending=False).reset_index(drop=True)

    active_year = int(scores.iloc[0]["year"])
    top_n = min(5, len(scores))
    top_years = scores["year"].iloc[:top_n].astype(int).tolist()

    return {
        "active_year": active_year,
        "top_years": top_years,
        "scores": scores,
    }
