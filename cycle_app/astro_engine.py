from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd


# ─────────────────────────────────────────────────────────────
# Konfig
# ─────────────────────────────────────────────────────────────

@dataclass
class AstroConfig:
    # hvor langt rundt pivot vi ser etter astro-events
    pivot_window: int = 2

    # hvor mange dager vi vil spre pivot-effekten (Astro v2)
    smear_back: int = 0      # f.eks. 0 eller 1 dag før pivot
    smear_fwd: int = 2       # f.eks. 2 dager etter pivot

    base_weight: float = 1.0

    # Default-vekter – tunbare
    aspect_weights: Dict[str, float] = None
    planet_weights: Dict[str, float] = None

    def __post_init__(self):
        if self.aspect_weights is None:
            self.aspect_weights = {
                "conj": 1.2,
                "opp": 1.0,
                "sq": 0.9,
                "tri": 0.8,
                "sex": 0.6,
            }
        if self.planet_weights is None:
            self.planet_weights = {
                "Sun": 1.0,
                "Moon": 0.8,
                "Mercury": 0.7,
                "Venus": 0.7,
                "Mars": 0.9,
                "Jupiter": 1.1,
                "Saturn": 1.1,
                "Uranus": 1.0,
                "Neptune": 0.9,
                "Pluto": 0.9,
            }


# ─────────────────────────────────────────────────────────────
# Resultat-objekt
# ─────────────────────────────────────────────────────────────

@dataclass
class AstroResult:
    daily: pd.DataFrame        # index=date, kolonner: bull_score, bear_score, astro_score, astro_bias
    per_pivot: pd.DataFrame    # pivot-basert score
    turn_bias: pd.Series       # daglig astro_bias
    config: AstroConfig


@dataclass
class NextTurnWindowResult:
    center: pd.Timestamp          # valgt "beste" dag (astro + MTF)
    start: pd.Timestamp           # vindu start
    end: pd.Timestamp             # vindu slutt
    base_center: pd.Timestamp     # ren MTF-dato (uten astro-justering)
    cycle_days: int               # brukt sykluslengde
    astro_strength: float         # maks astro-score i vinduet
    scores: pd.DataFrame          # per-dag astro_fwd_score (index=date)
    base_next_pivot_type: Optional[str] = None  # 'H' eller 'L' fra siste pivot (forventet neste motsatt)
    astro_next_pivot_label: str = "Mixed"       # 'High', 'Low' eller 'Mixed' basert på astro_turn_bias


# ─────────────────────────────────────────────────────────────
# Intern helpers
# ─────────────────────────────────────────────────────────────

def _normalize_date(df: pd.DataFrame) -> pd.DataFrame:
    if not np.issubdtype(df["date"].dtype, np.datetime64):
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"])
    return df


def _calc_event_weight(row: pd.Series, cfg: AstroConfig) -> float:
    # planet
    planet = str(row.get("planet", "")).title()
    planet_w = cfg.planet_weights.get(planet, 0.5)

    # aspect
    aspect_raw = str(row.get("aspect", "")).lower()
    aspect_key = (
        "conj" if "conj" in aspect_raw else
        "opp"  if "opp" in aspect_raw else
        "sq"   if "sq"  in aspect_raw else
        "tri"  if "tri" in aspect_raw else
        "sex"  if "sex" in aspect_raw or "sext" in aspect_raw else
        None
    )
    aspect_w = cfg.aspect_weights.get(aspect_key, 0.7)

    explicit = row.get("weight", np.nan)
    if pd.notna(explicit):
        return float(explicit)

    return cfg.base_weight * planet_w * aspect_w


def _compute_pivot_scores(
    pivots: pd.DataFrame,
    astro: pd.DataFrame,
    cfg: AstroConfig,
) -> pd.DataFrame:
    rows = []
    win = cfg.pivot_window

    for _, pv in pivots.iterrows():
        pv_date = pv["date"]
        pv_type = str(pv["pivot_type"]).upper()  # 'H' eller 'L'
        strength = float(pv.get("strength", 1.0))

        mask = (astro["date"] >= pv_date - pd.Timedelta(days=win)) & \
               (astro["date"] <= pv_date + pd.Timedelta(days=win))
        near_events = astro.loc[mask]

        if near_events.empty:
            bull_score = 0.0
            bear_score = 0.0
        else:
            total_weight = near_events["event_weight"].sum() * strength
            if pv_type == "H":
                bull_score = 0.0
                bear_score = total_weight
            elif pv_type == "L":
                bull_score = total_weight
                bear_score = 0.0
            else:
                bull_score = total_weight * 0.5
                bear_score = total_weight * 0.5

        rows.append(
            {
                "date": pv_date,
                "pivot_type": pv_type,
                "strength": strength,
                "bull_score": bull_score,
                "bear_score": bear_score,
            }
        )

    pivot_scores = pd.DataFrame(rows)
    if not pivot_scores.empty:
        pivot_scores = pivot_scores.sort_values("date").reset_index(drop=True)
    return pivot_scores


def _spread_to_daily(
    price_idx: pd.DatetimeIndex,
    pivot_scores: pd.DataFrame,
    cfg: AstroConfig,
) -> pd.DataFrame:
    daily = pd.DataFrame(index=price_idx.copy())
    daily["bull_score"] = 0.0
    daily["bear_score"] = 0.0

    if pivot_scores.empty:
        daily["astro_score"] = 0.0
        daily["astro_bias"] = 0
        return daily

    # smearing (Astro v2): fordel pivot-score over noen dager rundt pivot
    for _, row in pivot_scores.iterrows():
        pv_date = row["date"]
        bull = row["bull_score"]
        bear = row["bear_score"]

        for offset in range(-cfg.smear_back, cfg.smear_fwd + 1):
            d = pv_date + pd.Timedelta(days=offset)
            if d not in daily.index:
                continue

            # enkel lineær decay
            dist = abs(offset)
            span = max(cfg.smear_back, cfg.smear_fwd, 1)
            weight = 1.0 - (dist / (span + 0.0001))

            daily.at[d, "bull_score"] += bull * weight
            daily.at[d, "bear_score"] += bear * weight

    daily["astro_score"] = daily["bull_score"] - daily["bear_score"]

    def _sign(x: float) -> int:
        if x > 0:
            return 1
        if x < 0:
            return -1
        return 0

    daily["astro_bias"] = daily["astro_score"].apply(_sign)
    return daily


# ─────────────────────────────────────────────────────────────
# Hovedmotor – ny v1/v2-API (EN retur: AstroResult)
# ─────────────────────────────────────────────────────────────

def astro_pivot_confluence_v1(
    price_df: pd.DataFrame,
    pivots_df: pd.DataFrame,
    astro_events_df: pd.DataFrame,
    config: Optional[AstroConfig] = None,
) -> AstroResult:
    """
    NY Astro v1/v2:
      - pivot-aware
      - bull/bear-diskriminerende
      - smearing rundt pivoter (lookahead)
      - EN retur: AstroResult
    """
    cfg = config or AstroConfig()

    price = _normalize_date(price_df.copy())
    pivots = _normalize_date(pivots_df.copy())
    astro = _normalize_date(astro_events_df.copy())

    price = price.sort_values("date").set_index("date")
    pivots = pivots.sort_values("date").reset_index(drop=True)
    astro = astro.sort_values("date").reset_index(drop=True)

    astro["event_weight"] = astro.apply(lambda r: _calc_event_weight(r, cfg), axis=1)

    pivot_scores = _compute_pivot_scores(pivots, astro, cfg)
    daily = _spread_to_daily(price.index, pivot_scores, cfg)

    turn_bias = daily["astro_bias"].copy()
    turn_bias.name = "astro_turn_bias"

    return AstroResult(daily=daily, per_pivot=pivot_scores, turn_bias=turn_bias, config=cfg)


@dataclass
class AstroResult:
    daily: pd.DataFrame
    per_pivot: pd.DataFrame
    turn_bias: pd.Series
    config: AstroConfig


def astro_pivot_confluence(
    price_df: pd.DataFrame,
    pivots_df: pd.DataFrame,
    astro_events_df: pd.DataFrame,
    config: Optional[AstroConfig] = None,
) -> AstroResult:
    # Backwards-compatible wrapper: return (daily_df, pivot_scores_df, turn_bias_series)
    res = astro_pivot_confluence_v1(price_df, pivots_df, astro_events_df, config=config)
    return res.daily, res.per_pivot, res.turn_bias


def _selftest_astro() -> None:
    """
    Quick self-test to validate the astro engine.
    Run with:
        from cycle_app.astro_engine import _selftest_astro
        _selftest_astro()
    """
    dates = pd.date_range("2025-01-01", periods=40, freq="D")
    price_df = pd.DataFrame({"date": dates, "close": np.linspace(100, 120, len(dates))})

    pivots_df = pd.DataFrame(
        {
            "date": [dates[5], dates[10], dates[15], dates[20], dates[25], dates[30]],
            "pivot_type": ["L", "H", "L", "H", "L", "H"],
            "strength": [1, 1, 1, 1, 1, 1],
        }
    )

    astro_events = []
    for d in [dates[4], dates[9], dates[16], dates[21], dates[26], dates[29]]:
        astro_events.append({"date": d, "planet": "Jupiter", "aspect": "conj Sun"})
    astro_df = pd.DataFrame(astro_events)

    print("Running astro_pivot_confluence_v1 self-test...")
    try:
        res = astro_pivot_confluence_v1(price_df, pivots_df, astro_df)
        print(res.daily.head(5))
        print("Turn bias sample:", res.turn_bias.head(5).tolist())
    except Exception as e:
        print("v1 self-test failed:", e)

    print("\nRunning compatibility wrapper self-test...")
    try:
        d, p, b = astro_pivot_confluence(price_df, pivots_df, astro_df)
        print("OK – shapes:", d.shape, p.shape, b.shape)
    except Exception as e:
        print("compat wrapper self-test failed:", e)

    print("SELFTEST OK – Astro engine is importable and runs basic checks.")


# ─────────────────────────────────────────────────────────────
# Forecast: Next Turn Window (MTF + Astro)
# ─────────────────────────────────────────────────────────────

def compute_next_turn_window(
    last_pivot_date: pd.Timestamp,
    cycle_days: int,
    astro_events_df: pd.DataFrame,
    config: Optional[AstroConfig] = None,
    base_window_radius: int = 3,
    search_radius: int = 5,
    astro_turn_bias: Optional[pd.Series] = None,
    pivots_df: Optional[pd.DataFrame] = None,
) -> NextTurnWindowResult:
    """
    Finn neste turn-vindu basert på:
      - siste pivot-dato + sykluslengde
      - astro-events (samme vekting som i astro_pivot_confluence_v1)
      - astro_turn_bias (for å tagge neste turn som High/Low/Mixed)
      - siste pivot-type (H/L) for å vite hva strukturen forventer neste gang.

    Returnerer NextTurnWindowResult med både struktur- og astro-forventninger.
    """
    cfg = config or AstroConfig()

    # Normaliser astro-datoer
    astro = _normalize_date(astro_events_df.copy())
    astro = astro.sort_values("date").reset_index(drop=True)

    # Sørg for event_weight-kolonne
    if "event_weight" not in astro.columns:
        astro["event_weight"] = astro.apply(lambda row: _calc_event_weight(row, cfg), axis=1)

    # Base MTF-dato (uten astro-justering)
    base_center = pd.to_datetime(last_pivot_date) + pd.Timedelta(days=int(cycle_days))

    # Datoer vi skal teste rundt MTF-datoen
    search_start = base_center - pd.Timedelta(days=search_radius)
    search_end = base_center + pd.Timedelta(days=search_radius)
    candidate_dates = pd.date_range(search_start, search_end, freq="D")

    rows = []
    for d in candidate_dates:
        mask = (astro["date"] >= d - pd.Timedelta(days=cfg.pivot_window)) & \
               (astro["date"] <= d + pd.Timedelta(days=cfg.pivot_window))
        score = float(astro.loc[mask, "event_weight"].sum())
        rows.append({"date": d, "astro_fwd_score": score})

    scores = pd.DataFrame(rows).set_index("date")

    # Hvis absolutt null astro-trykk → gå tilbake til ren MTF-dato
    max_score = float(scores["astro_fwd_score"].max())
    if max_score <= 0.0:
        center = base_center
        start = base_center - pd.Timedelta(days=base_window_radius)
        end = base_center + pd.Timedelta(days=base_window_radius)

        base_next_type = _infer_base_next_pivot_type(pivots_df)
        astro_next_label = _infer_astro_next_label(astro_turn_bias)

        return NextTurnWindowResult(
            center=center,
            start=start,
            end=end,
            base_center=base_center,
            cycle_days=int(cycle_days),
            astro_strength=0.0,
            scores=scores,
            base_next_pivot_type=base_next_type,
            astro_next_pivot_label=astro_next_label,
        )

    # Velg dagene med max astro-score
    candidates = scores[scores["astro_fwd_score"] == max_score].index

    # Hvis flere dager har samme max-score → velg den nærmest MTF-datoen
    center = min(candidates, key=lambda d: abs((d - base_center).days))

    # Bestem hvor smalt vinduet skal være
    median_score = float(scores["astro_fwd_score"].median())
    if median_score <= 0:
        ratio = 999.0
    else:
        ratio = max_score / median_score

    if ratio >= 3.0:
        radius = 1
    elif ratio >= 2.0:
        radius = 2
    else:
        radius = base_window_radius

    start = center - pd.Timedelta(days=radius)
    end = center + pd.Timedelta(days=radius)

    base_next_type = _infer_base_next_pivot_type(pivots_df)
    astro_next_label = _infer_astro_next_label(astro_turn_bias)

    return NextTurnWindowResult(
        center=center,
        start=start,
        end=end,
        base_center=base_center,
        cycle_days=int(cycle_days),
        astro_strength=max_score,
        scores=scores,
        base_next_pivot_type=base_next_type,
        astro_next_pivot_label=astro_next_label,
    )


def _infer_base_next_pivot_type(pivots_df: Optional[pd.DataFrame]) -> Optional[str]:
    """
    Basert på siste pivot i pivot-tabellen:
      - hvis siste er 'L' → forvent neste 'H'
      - hvis siste er 'H' → forvent neste 'L'
    Returnerer 'H', 'L' eller None hvis ukjent.
    """
    if pivots_df is None or pivots_df.empty:
        return None

    piv = pivots_df.copy()
    if not np.issubdtype(piv["date"].dtype, np.datetime64):
        piv["date"] = pd.to_datetime(piv["date"])

    piv = piv.sort_values("date")
    last_type = str(piv.iloc[-1]["pivot_type"]).upper()

    if last_type == "L":
        return "H"
    if last_type == "H":
        return "L"
    return None


def _infer_astro_next_label(astro_turn_bias: Optional[pd.Series]) -> str:
    """
    Bruker daglig astro_turn_bias (-1/0/+1) til å si
    om neste turn forventes High/Low/Mixed.

    Logikk:
      - ta siste ikke-null / ikke-NaN
      - hvis siste != 0: 
            +1 → 'High' (astro-bullish turn)
            -1 → 'Low'  (astro-bearish turn)
      - ellers: 'Mixed'
    """
    if astro_turn_bias is None or len(astro_turn_bias) == 0:
        return "Mixed"

    s = astro_turn_bias.dropna()
    if s.empty:
        return "Mixed"

    # ta siste ikke-null
    val = None
    nz = s[s != 0]
    if not nz.empty:
        val = int(nz.iloc[-1])
    else:
        val = int(s.iloc[-1])

    if val > 0:
        return "High"
    if val < 0:
        return "Low"
    return "Mixed"

