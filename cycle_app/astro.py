from __future__ import annotations
import math
import pandas as _pd
import numpy as np
from dataclasses import dataclass
from typing import Dict, Tuple, List

# We default to Swiss Ephemeris (pyswisseph). If not installed, we raise a clear error.
try:
    import swisseph as swe
except Exception as e:
    swe = None

PLANET_MAP = {
    "Sun": 0,
    "Moon": 1,
    "Mercury": 2,
    "Venus": 3,
    "Mars": 4,
    "Jupiter": 5,
    "Saturn": 6,
    "Uranus": 7,
    "Neptune": 8,
    "Pluto": 9,
}

ASPECTS = [0, 60, 90, 120, 180]
ASPECT_W = {0: 1.2, 60: 0.9, 90: 1.0, 120: 0.9, 180: 1.1}

# --- Combo tables from Top-2025 report ---
BULL_COMBOS = [
    (("Mercury", "Venus"), 72, "Sluttfase-eufori"),
    (("Venus", "Jupiter"), 61, "Over-ekspansjon"),
    (("Mercury", "Mars"), 57, "Hyperaktiv volumfase"),
    (("Sun", "Venus", "Mercury"), 54, "Solar exhaustion"),
    (("Jupiter", "Saturn"), 49, "Makro-overgang"),
    (("Mars", "Jupiter"), 46, "Parabolsk fase"),
    (("Mercury", "Saturn"), 44, "Advarsel før topp"),
    (("Venus", "Uranus"), 42, "Shock / reversal"),
    (("Sun", "Jupiter"), 38, "Makrotopp"),
    (("Mercury", "Neptune"), 34, "Hope-rally"),
]

BEAR_COMBOS = [
    (("Saturn", "Neptune"), 79, "Psykologisk kapitulasjon"),
    (("Jupiter", "Saturn"), 73, "Syklus-gjenstart"),
    (("Venus", "Saturn"), 68, "Likviditetsbunn"),
    (("Sun", "Saturn"), 63, "Finale wash-out"),
    (("Mars", "Neptune"), 60, "Defensiv kapitulasjon"),
    (("Mercury", "Saturn"), 58, "Narrativ-endring"),
    (("Venus", "Jupiter"), 54, "Tidlig recovery"),
    (("Mercury", "Mars"), 51, "Bear-trap"),
    (("Sun", "Neptune"), 47, "Hope-fase"),
    (("Uranus", "Saturn"), 45, "Langsiktig bunn"),
]

MIX_SIGNALS = [
    (("Mercury","Venus"), ("Jupiter","Saturn"), 65, "Makrotopp"),
    (("Mercury","Venus"), ("Saturn","Neptune"), 59, "Full reversal"),
    (("Mars","Venus"), ("Jupiter","Saturn","Neptune"), 52, "Transition → Bear"),
    (("Mercury","Saturn"), ("Jupiter","Venus"), 48, "Varsel før korreksjon"),
]

# adjust aspect weights slightly for Top-2025 mapping
ASPECT_W = {0: 1.15, 60: 0.90, 90: 1.00, 120: 0.90, 180: 1.10}


def _best_aspect_closeness(d: float, orb: float) -> tuple[float, int | None, float | None]:
    """
    Returns (closeness 0..1, aspect, dist_to_aspect)
    """
    best = None
    for asp in ASPECTS:
        dist = abs(d - asp)
        if dist <= orb:
            if best is None or dist < best[0]:
                best = (dist, asp)
    if best is None:
        return 0.0, None, None
    dist, asp = best
    closeness = max(0.0, 1.0 - dist / orb)
    return float(closeness), int(asp), float(dist)


def combo_hit(lon_row: dict, combo: tuple[str, ...], orb: float) -> dict:
    """
    Score a combo by scanning all pairs inside the combo and taking the strongest aspect hit.
    For triples (A,B,C): score = mean(bestPair(A,B), bestPair(A,C), bestPair(B,C)).
    """
    pls = list(combo)
    pairs = [(pls[i], pls[j]) for i in range(len(pls)) for j in range(i+1, len(pls))]

    pair_details = []
    for a,b in pairs:
        la = lon_row.get(a); lb = lon_row.get(b)
        if la is None or lb is None:
            continue
        d = _angdiff(float(la), float(lb))
        closeness, asp, dist = _best_aspect_closeness(d, orb)
        if asp is not None:
            pair_details.append({
                "pair": f"{a}-{b}",
                "aspect": asp,
                "dist": dist,
                "closeness": closeness,
                "weighted": closeness * ASPECT_W.get(asp, 1.0)
            })

    if not pair_details:
        return {"score": 0.0, "details": []}

    score = float(np.mean([x["weighted"] for x in pair_details]))
    return {"score": score, "details": pair_details}


def astro_combo_scores_for_date(lons_df: _pd.DataFrame, date: _pd.Timestamp, orb: float):
    """
    lons_df: columns = Date + planet longitudes (0..360)
    returns dict with bull/bear/mix + explain
    """
    d = _pd.to_datetime(date).normalize()
    row = lons_df.loc[lons_df["Date"] == d]
    if row.empty:
        return {"bull": 0.0, "bear": 0.0, "mix": 0.0, "explain": {}}

    r = row.iloc[0].to_dict()
    lon_row = {k: r.get(k) for k in r.keys() if k != "Date"}

    bull_hits = []
    for combo, pct, meaning in BULL_COMBOS:
        h = combo_hit(lon_row, combo, orb)
        if h["score"] > 0:
            bull_hits.append({
                "combo": "+".join(combo),
                "pct": pct,
                "meaning": meaning,
                "score": h["score"],
                "wscore": h["score"] * (pct / 100.0),
                "pairs": h["details"],
            })

    bear_hits = []
    for combo, pct, meaning in BEAR_COMBOS:
        h = combo_hit(lon_row, combo, orb)
        if h["score"] > 0:
            bear_hits.append({
                "combo": "+".join(combo),
                "pct": pct,
                "meaning": meaning,
                "score": h["score"],
                "wscore": h["score"] * (pct / 100.0),
                "pairs": h["details"],
            })

    bull_hits.sort(key=lambda x: x["wscore"], reverse=True)
    bear_hits.sort(key=lambda x: x["wscore"], reverse=True)

    bull = float(sum(x["wscore"] for x in bull_hits[:3]))
    bear = float(sum(x["wscore"] for x in bear_hits[:3]))

    mix_hits = []
    for price_combo, range_combo, pct, meaning in MIX_SIGNALS:
        hp = combo_hit(lon_row, price_combo, orb)
        hr = combo_hit(lon_row, range_combo, orb)
        if hp["score"] > 0 and hr["score"] > 0:
            mix_hits.append({
                "pattern": f"{'+'.join(price_combo)}(P) & {'+'.join(range_combo)}(R)",
                "pct": pct,
                "meaning": meaning,
                "wscore": (hp["score"] + hr["score"]) * 0.5 * (pct / 100.0),
                "price": hp["details"],
                "range": hr["details"],
            })

    mix_hits.sort(key=lambda x: x["wscore"], reverse=True)
    mix = float(sum(x["wscore"] for x in mix_hits[:2]))

    explain = {
        "bull_top": bull_hits[:3],
        "bear_top": bear_hits[:3],
        "mix_top": mix_hits[:2],
    }
    return {"bull": bull, "bear": bear, "mix": mix, "explain": explain}


def build_ephemeris_df(start: _pd.Timestamp, end: _pd.Timestamp, planets: List[str] = None, time_utc: str = "00:00", orb: float = 2.0) -> _pd.DataFrame:
    """Build ephemeris/features DF for a date range (inclusive).

    Returns the features DataFrame (Date, trig_total, trig_hits, asp_strength_*, keypair_*, ...)
    """
    if planets is None:
        planets = list(PLANET_MAP.keys())
    dates = _pd.date_range(start=_pd.to_datetime(start).normalize(), end=_pd.to_datetime(end).normalize(), freq="D")
    if len(dates) == 0:
        return _pd.DataFrame()
    lons = planet_longitudes(_pd.DatetimeIndex(dates.values), planets, time_utc=time_utc)
    feats = astro_state_features(lons, planets, tuple(ASPECTS), orb)
    # ensure Date normalized
    feats["Date"] = _pd.to_datetime(feats["Date"]).dt.normalize()
    return feats


def normalize_astro_output(raw):
    """Normalize various possible return shapes from astro functions into a dict:
    {'astro_hot': float, 'bias': str, 'bull': float, 'bear': float, 'mix': float, 'detail': obj}
    Handles dicts, tuples, lists robustly.
    """
    bull = bear = mix = 0.0
    detail = None
    astro_hot = None
    bias = "Mixed"

    try:
        if isinstance(raw, dict):
            # common shapes
            bull = float(raw.get("bull", raw.get("Bull", 0)) or 0)
            bear = float(raw.get("bear", raw.get("Bear", 0)) or 0)
            mix  = float(raw.get("mix", raw.get("Mix", 0)) or 0)
            astro_hot = raw.get("astro_hot") if raw.get("astro_hot") is not None else raw.get("hot")
            bias = raw.get("bias", raw.get("Bias", bias)) or bias
            detail = raw.get("detail") or raw.get("explain") or raw.get("events")
        elif isinstance(raw, (list, tuple)):
            if len(raw) >= 3:
                bull = float(raw[0] or 0)
                bear = float(raw[1] or 0)
                mix  = float(raw[2] or 0)
                detail = raw[3] if len(raw) > 3 else None
            elif len(raw) == 1:
                astro_hot = float(raw[0] or 0)
        else:
            # unknown
            pass
    except Exception:
        pass

    if astro_hot is None:
        try:
            astro_hot = float(max(bull, bear, mix))
        except Exception:
            astro_hot = 50.0

    try:
        if bull > bear * 1.15:
            bias = "High"
        elif bear > bull * 1.15:
            bias = "Low"
        else:
            bias = bias or "Mixed"
    except Exception:
        bias = bias or "Mixed"

    return {
        "astro_hot": float(astro_hot),
        "bias": bias,
        "bull": float(bull),
        "bear": float(bear),
        "mix": float(mix),
        "detail": detail,
    }

def _jd_from_timestamp(ts: _pd.Timestamp) -> float:
    # Julian day in UT
    y, m, d = ts.year, ts.month, ts.day
    hour = ts.hour + ts.minute/60 + ts.second/3600
    return swe.julday(y, m, d, hour)

def planet_longitudes(dates: _pd.DatetimeIndex, planets: List[str], time_utc: str = "00:00") -> _pd.DataFrame:
    """Return ecliptic longitudes (0..360) for planets for each date."""
    if swe is None:
        raise ImportError("pyswisseph (swisseph) is required for astro layer. Install: pip install pyswisseph")

    hh, mm = [int(x) for x in time_utc.split(":")]
    rows = []
    for d in dates:
        ts = _pd.Timestamp(d).tz_localize(None).replace(hour=hh, minute=mm)
        jd = _jd_from_timestamp(ts)
        row = {"Date": _pd.Timestamp(d).normalize()}
        for p in planets:
            pid = PLANET_MAP[p]
            calc_result = swe.calc_ut(jd, pid)
            # pyswisseph may return different shapes depending on version:
            # - older: (lon, lat, dist, ...)
            # - some builds: ((lon, lat, dist), ...)
            try:
                first = calc_result[0]
                if isinstance(first, (tuple, list)):
                    lon_val = first[0]
                else:
                    lon_val = first
                lon = float(lon_val) % 360.0
            except Exception:
                try:
                    # fallback: try to coerce calc_result directly
                    lon = float(calc_result) % 360.0
                except Exception:
                    lon = float("nan")
            row[p] = lon
        rows.append(row)
    return _pd.DataFrame(rows).sort_values("Date")

def _angle_diff(a: float, b: float) -> float:
    """Smallest absolute difference in degrees (0..180)."""
    d = abs((a - b + 180.0) % 360.0 - 180.0)
    return d


def _angdiff(a, b):
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def aspect_trigger_index(lon_row: dict, orb_deg: float = 2.0):
    """
    lon_row: dict planet->longitude degrees (0..360)
    returns (trigger_score, hits)
    """
    planets = [p for p in lon_row.keys() if p != "Date"]
    score = 0.0
    hits = 0

    for i in range(len(planets)):
        for j in range(i+1, len(planets)):
            p1, p2 = planets[i], planets[j]
            try:
                d = _angdiff(float(lon_row[p1]), float(lon_row[p2]))
            except Exception:
                continue

            best = None
            for asp in ASPECTS:
                dist = abs(d - asp)
                if dist <= orb_deg:
                    if best is None or dist < best[0]:
                        best = (dist, asp)

            if best is not None:
                dist, asp = best
                closeness = max(0.0, 1.0 - dist / orb_deg)
                score += ASPECT_W.get(asp, 1.0) * closeness
                hits += 1

    # lunar syzygy boost (Sun-Moon near 0/180)
    if "Sun" in lon_row and "Moon" in lon_row:
        try:
            sm = _angdiff(float(lon_row["Sun"]), float(lon_row["Moon"]))
            if abs(sm - 0) <= orb_deg or abs(sm - 180) <= orb_deg:
                score += 1.5
        except Exception:
            pass

    return float(score), int(hits)


def astro_trigger_df(lons: _pd.DataFrame, orb_deg: float = 2.0) -> _pd.DataFrame:
    """Build a small DataFrame with Date, astro_trig, astro_hits per row from lons DataFrame."""
    rows = []
    for _, r in lons.iterrows():
        row = {"Date": _pd.to_datetime(r["Date"]).normalize()}
        trig, hits = aspect_trigger_index(r.to_dict(), orb_deg=orb_deg)
        row["astro_trig"] = trig
        row["astro_hits"] = hits
        rows.append(row)
    return _pd.DataFrame(rows).sort_values("Date")


def astro_pivot_score(price_df, astro_df, pivots, turn_tol_days: int):
    """Pivot-aware astro score as described in the MVP guidance.
    Returns 0..100 score.
    """
    a = astro_df[["Date", "astro_trig", "astro_hits"]].copy()
    a["Date"] = _pd.to_datetime(a["Date"]).dt.normalize()
    p = price_df[["Date"]].copy()
    p["Date"] = _pd.to_datetime(p["Date"]).dt.normalize()

    m = p.merge(a, on="Date", how="left")
    m["astro_trig"] = m["astro_trig"].fillna(0.0)

    if len(m) < 50 or pivots is None or len(pivots) < 3:
        return 40.0

    pv_dates = [_pd.to_datetime(d).normalize() for d in pivots]
    window_max = []
    for d in pv_dates:
        lo = d - _pd.Timedelta(days=turn_tol_days)
        hi = d + _pd.Timedelta(days=turn_tol_days)
        w = m[(m["Date"] >= lo) & (m["Date"] <= hi)]["astro_trig"]
        if len(w):
            window_max.append(float(w.max()))

    if not window_max:
        return 35.0

    mean_trig = float(np.mean(window_max))
    top_trig = float(np.percentile(window_max, 80))

    raw = 60.0 * (mean_trig / (mean_trig + 3.0)) + 40.0 * (top_trig / (top_trig + 4.0))
    return float(np.clip(raw, 0, 100))

def astro_state_features(lons: _pd.DataFrame, planets: List[str], aspects: Tuple[int,...], orb: float) -> _pd.DataFrame:
    """Build daily astro feature vector.

    Continuous (not binary), so the score varies across days.
    Output includes:
      - asp_strength_{asp}: summed closeness across all planet pairs for each aspect
      - trig_total: total trigger strength across all aspects (continuous)
      - trig_hits: how many pair-aspect hits were inside orb
      - keypair_{A}_{B}_{asp}: closeness (0..1) for key pairs
    """
    def _angdiff(a: float, b: float) -> float:
        d = abs(a - b) % 360.0
        return min(d, 360.0 - d)

    rows = []
    pls = planets[:]
    pairs = [(pls[i], pls[j]) for i in range(len(pls)) for j in range(i+1, len(pls))]

    key_pairs = [("Sun","Moon"),("Mercury","Venus"),("Mars","Jupiter"),("Jupiter","Saturn")]

    for _, r in lons.iterrows():
        feat = {"Date": r["Date"]}

        trig_total = 0.0
        trig_hits = 0

        # init aspect strength accumulators
        for asp in aspects:
            feat[f"asp_strength_{asp}"] = 0.0

        # key pair closeness (0..1)
        for a,b in key_pairs:
            for asp in aspects:
                feat[f"keypair_{a}_{b}_{asp}"] = 0.0

        for a, b in pairs:
            la = float(r.get(a, np.nan))
            lb = float(r.get(b, np.nan))
            if not np.isfinite(la) or not np.isfinite(lb):
                continue

            d = _angdiff(la, lb)

            # keep the strongest aspect hit inside orb for this pair
            best_asp = None
            best_dist = None
            for asp in aspects:
                dist = abs(d - float(asp))
                if dist <= orb:
                    if best_dist is None or dist < best_dist:
                        best_dist = dist
                        best_asp = asp

            if best_asp is None:
                continue

            closeness = max(0.0, 1.0 - float(best_dist) / float(orb))
            feat[f"asp_strength_{best_asp}"] += closeness
            trig_total += closeness
            trig_hits += 1

            # key pair
            if (a,b) in key_pairs or (b,a) in key_pairs:
                x,y = (a,b) if (a,b) in key_pairs else (b,a)
                k = f"keypair_{x}_{y}_{best_asp}"
                feat[k] = max(feat[k], closeness)

        # lunar syzygy booster (Sun–Moon near 0/180)
        feat["syzygy_boost"] = 0.0
        if "Sun" in planets and "Moon" in planets:
            la = float(r.get("Sun", np.nan))
            lb = float(r.get("Moon", np.nan))
            if np.isfinite(la) and np.isfinite(lb):
                sm = _angdiff(la, lb)
                if abs(sm - 0.0) <= orb or abs(sm - 180.0) <= orb:
                    trig_total += 1.5
                    feat["syzygy_boost"] = 1.0

        feat["trig_total"] = float(trig_total)
        feat["trig_hits"] = int(trig_hits)
        rows.append(feat)

    return _pd.DataFrame(rows)


def zodiac_bins(lons: _pd.DataFrame, planets: List[str]) -> _pd.DataFrame:
    """Create 12-bin zodiac features:
    - For each planet produce a bin index 0..11 (30-degree buckets)
    - Also produce aggregated bin counts: `bin_count_0`..`bin_count_11` counting how many planets are in each bin
    """
    rows = []
    for _, r in lons.iterrows():
        row = {"Date": r["Date"]}
        # planet bins
        bin_counts = [0] * 12
        for p in planets:
            ang = float(r[p]) % 360.0
            b = int(math.floor(ang / 30.0)) % 12
            row[f"{p}_bin"] = b
            bin_counts[b] += 1
        # aggregated counts
        for i in range(12):
            row[f"bin_count_{i}"] = bin_counts[i]
        rows.append(row)
    return _pd.DataFrame(rows)

def similarity_score(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Cosine similarity between rows of X and vector y."""
    Xn = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-12)
    yn = y / (np.linalg.norm(y) + 1e-12)
    return (Xn @ yn)

def astro_pivot_confluence(features: _pd.DataFrame, pivots: _pd.DataFrame, tol_days: int = 3):
    """Pivot-aware Astro score using continuous trig_total.

    If pivot windows tend to have higher astro trigger than non-pivot days,
    and today's trigger is elevated vs baseline -> score rises.
    """
    if features is None or len(features) < 60 or pivots is None or len(pivots) < 4:
        return {"astro_hot": 50.0, "bias": "Mixed", "detail": {"reason": "insufficient_history_or_pivots"}}

    fx = features.copy().sort_values("Date").reset_index(drop=True)
    fx["Date"] = _pd.to_datetime(fx["Date"]).dt.normalize()

    if "trig_total" not in fx.columns:
        # fallback to old similarity method if trig_total missing
        cols = [c for c in fx.columns if c != "Date"]
        F = fx[cols].astype(float).values
        y = F[-1]
        sim = similarity_score(F[:-1], y)
        return {"astro_hot": float(np.clip(50 + 50*(sim.mean() - 0.5), 0, 100)),
                "bias": "Mixed",
                "detail": {"reason": "missing_trig_total"}}

    # ensure we work with a clean 0..N-1 index so boolean masks align
    dates = fx["Date"].reset_index(drop=True)
    mask_pivot = np.zeros(len(fx), dtype=bool)

    pv = pivots.copy()
    pv["Date"] = _pd.to_datetime(pv["Date"]).dt.normalize()
    pv_dates = pv["Date"].dropna().tolist()

    for d in pv_dates:
        lo = d - _pd.Timedelta(days=tol_days)
        hi = d + _pd.Timedelta(days=tol_days)
        # compare against the values array to avoid index-alignment issues
        mask_pivot |= (dates.values >= lo) & (dates.values <= hi)

    # exclude today's row from distributions
    if len(mask_pivot) > 0:
        mask_pivot[-1] = False

    trig = fx["trig_total"].astype(float).values
    today_trig = float(trig[-1])

    pivot_vals = trig[:-1][mask_pivot[:-1]]
    non_vals = trig[:-1][~mask_pivot[:-1]]

    if len(pivot_vals) < 10 or len(non_vals) < 20:
        return {"astro_hot": 50.0, "bias": "Mixed", "detail": {"reason": "too_few_samples"}}

    pivot_mean = float(np.mean(pivot_vals))
    non_mean = float(np.mean(non_vals))
    non_std = float(np.std(non_vals) + 1e-9)

    z = (today_trig - non_mean) / non_std
    uplift = (pivot_mean - non_mean) / (abs(non_mean) + 1e-9)

    score_z = 50.0 + 35.0 * np.tanh(z / 1.5)
    score_u = 50.0 + 35.0 * np.tanh(uplift / 0.6)

    astro_hot = float(np.clip(0.6 * score_z + 0.4 * score_u, 0, 100))

    # bias: compare trigger strength around recent High pivots vs Low pivots
    bias = "Mixed"
    try:
        pv2 = pv[pv["Date"] >= (fx["Date"].iloc[-1] - _pd.Timedelta(days=365))]
        # support both 'Type' and 'type' casing
        tcol = "Type" if "Type" in pv2.columns else ("type" if "type" in pv2.columns else None)
        highs = pv2[pv2[tcol] == "H"]["Date"].tolist() if tcol is not None else []
        lows = pv2[pv2[tcol] == "L"]["Date"].tolist() if tcol is not None else []

        def _mean_window(dates_list):
            vals = []
            for d in dates_list:
                lo = d - _pd.Timedelta(days=tol_days)
                hi = d + _pd.Timedelta(days=tol_days)
                w = fx[(fx["Date"] >= lo) & (fx["Date"] <= hi)]["trig_total"]
                if len(w):
                    vals.append(float(w.max()))
            return float(np.mean(vals)) if vals else None

        mh = _mean_window(highs)
        ml = _mean_window(lows)
        if mh is not None and ml is not None:
            if mh > ml * 1.05:
                bias = "High"
            elif ml > mh * 1.05:
                bias = "Low"
            else:
                bias = "Mixed"
    except Exception:
        bias = "Mixed"

    return {
        "astro_hot": astro_hot,
        "bias": bias,
        "detail": {
            "today_trig": today_trig,
            "pivot_mean": pivot_mean,
            "nonpivot_mean": non_mean,
            "z_vs_nonpivot": float(z),
            "uplift": float(uplift),
            "n_pivot_vals": int(len(pivot_vals)),
            "n_nonpivot_vals": int(len(non_vals)),
            "tol_days": int(tol_days),
        }
    }
