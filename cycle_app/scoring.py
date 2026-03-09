from __future__ import annotations
import numpy as np
import pandas as _pd
from dataclasses import dataclass
from .data import get_benchmark_returns
from .fundamentals import get_ticker_meta
from .pivots import detect_pivots
from .analog import best_year_analogs
from .analog_engine import find_best_analog_year, find_best_analog_year_with_astro, build_analog_forecast_path, classify_analog_quality
from .mtf import fit_cycles
from .astro import planet_longitudes, astro_state_features, astro_trigger_df, astro_pivot_score, astro_pivot_confluence, _angdiff, _best_aspect_closeness, normalize_astro_output
from .astro_engine import astro_pivot_confluence_v1, AstroConfig as AstroEngineConfig, compute_next_turn_window, NextTurnWindowResult

@dataclass
class TickerScore:
    ticker: str
    total: float
    mtf: float
    analog: float
    astro: float
    structure: float
    cycle_len: int | None
    next_turn: str
    bias: str
    analog_years: str
    active_analog_year: int | None
    analog_window: str
    analog_quality: str
    sector: str
    industry: str
    ret20: float
    ret60: float
    ret120: float
    rel20: float
    rel60: float
    rel120: float
    days_to_turn: int | None
    astro_detail: dict | None
    phase_label: str = "Unknown"
    phase_pos: float | None = None
    drawdown_ath: float | None = None
    investment_score: float | None = None
    investment_rating: str = "N/A"
    analog_year_label: str = "Neutral"
    _debug_days_to_turn: str = ""  # debug info for DaysToTurn parsing

def _structure_score(df: _pd.DataFrame, lookback_days: int) -> float:
    # simple: trend + vol penalty
    dfx = df.dropna(subset=["Adj Close","Close"]).copy()
    px = dfx["Adj Close"].fillna(dfx["Close"]).astype(float)
    r = px.pct_change().dropna()
    if len(r) < 60:
        return 50.0
    lb = min(lookback_days, len(px)-1)
    ret = float(px.iloc[-1]/px.iloc[-lb] - 1.0)
    vol = float(r.tail(lb).std() * np.sqrt(252))
    # map ret and vol to 0..100
    ret_s = 50 + 50*np.tanh(ret/0.25)
    vol_s = 50 - 50*np.tanh((vol-0.2)/0.2)  # >0.2 vol penalized
    return float(np.clip(0.6*ret_s + 0.4*vol_s, 0, 100))

def score_ticker(df: _pd.DataFrame, ticker: str, cfg):
    # pivots
    piv = detect_pivots(df, order=cfg.pivot_order, min_sep=cfg.min_pivot_separation)

    # ===== ASTRO FIRST (needed for analog v2) =====
    # Use last ~2 years of features for stability (or as much as available)
    astro_score = 50.0
    bias = "Mixed"
    astro_detail = None
    lons = None  # Initialize lons for use in analog
    astro_events_df = None  # Initialize for use in next turn window calculation
    astro_res = None  # Initialize for use in next turn window calculation
    
    try:
        dfx = df.dropna(subset=["Date"]).copy()
        dates = _pd.to_datetime(dfx["Date"]).dt.normalize()
        # limit to last 3 years of daily rows for speed
        if len(dates) > 900:
            dates = dates.iloc[-900:]
        lons = planet_longitudes(_pd.DatetimeIndex(dates.values), list(cfg.planets), time_utc=cfg.astro_time_utc)

        # Build simple astro_events_df from longitudes: one event per pair when an aspect is within orb
        rows = []
        aspects_map = {0: "conj", 180: "opp", 90: "sq", 60: "tri", 120: "tri"}
        orb = float(cfg.aspect_orb_deg)
        for _, r in lons.iterrows():
            row_date = _pd.to_datetime(r["Date"]).normalize()
            pls = [p for p in r.index if p != "Date"]
            for i in range(len(pls)):
                for j in range(i + 1, len(pls)):
                    a = pls[i]; b = pls[j]
                    try:
                        la = float(r[a]); lb = float(r[b])
                    except Exception:
                        continue
                    d = _angdiff(la, lb)
                    closeness, asp, dist = _best_aspect_closeness(d, orb)
                    if asp is not None and closeness > 0:
                        rows.append({"date": row_date, "planet": f"{a}-{b}", "aspect": aspects_map.get(asp, str(asp)), "weight": float(closeness)})

        astro_events_df = _pd.DataFrame(rows)

        # prepare price_df and pivots_df for engine
        price_df = dfx[["Date", "Adj Close"]].copy()
        price_df.columns = ["date", "close"]

        pivots_df = _pd.DataFrame()
        try:
            if piv is None or len(piv) == 0:
                pivots_df = _pd.DataFrame(columns=["date", "pivot_type"])
            else:
                pivots_df = piv.copy()
                if "Date" in pivots_df.columns:
                    pivots_df = pivots_df.rename(columns={"Date": "date"})
                if "Type" in pivots_df.columns:
                    pivots_df = pivots_df.rename(columns={"Type": "pivot_type"})
                if "type" in pivots_df.columns and "pivot_type" not in pivots_df.columns:
                    pivots_df = pivots_df.rename(columns={"type": "pivot_type"})
                pivots_df = pivots_df[[c for c in ["date", "pivot_type", "strength"] if c in pivots_df.columns]]
        except Exception:
            pivots_df = _pd.DataFrame(columns=["date", "pivot_type"])

        # call Astro v1 engine with tuned parameters for better signal
        # PIVOT-AWARE ASTRO (NEW)
        try:
            a_cfg = AstroEngineConfig(
                pivot_window=int(cfg.turn_tolerance_days) + 1,  # wider window
                smear_back=1,   # effect reaches back 1 day
                smear_fwd=4,    # effect extends 4 days forward
            )
            astro_res = astro_pivot_confluence_v1(price_df=price_df.reset_index().rename(columns={"index":"date"}) if "date" not in price_df.columns else price_df, pivots_df=pivots_df, astro_events_df=astro_events_df, config=a_cfg)
            # extract today's astro score/bias from pivot-aware engine
            # Use last N days average (last day might be very small if no recent pivot confluence)
            last_n_days = 10
            recent_astro_scores = astro_res.daily["astro_score"].iloc[-last_n_days:]
            raw_astro = float(recent_astro_scores.mean())  # average of last 10 days
            astro_score = float(np.clip(raw_astro * 3.0, 0, 100))  # scale with factor 3.0 for dashboard 0-100 range
            bias_val = int(astro_res.daily["astro_bias"].iloc[-1])  # use latest bias, not average
            bias = "High" if bias_val == 1 else ("Low" if bias_val == -1 else "Mixed")
            astro_detail = {"per_pivot": astro_res.per_pivot.to_dict(orient="records")}
        except Exception as e0:
            # fallback: use old feature-based astro only if v1 engine completely fails
            import traceback
            print(f"[ASTRO DEBUG] astro_pivot_confluence_v1 failed: {e0}")
            traceback.print_exc()
            try:
                trig_df = astro_trigger_df(lons, orb_deg=cfg.aspect_orb_deg)
                astro_score = float(astro_pivot_score(dfx, trig_df, piv, turn_tol_days=cfg.turn_tolerance_days))
                feats = astro_state_features(lons, list(cfg.planets), tuple(cfg.aspects), cfg.aspect_orb_deg)
                raw_ac = astro_pivot_confluence(feats, piv, tol_days=cfg.turn_tolerance_days)
                from .astro import normalize_astro_output
                nac = normalize_astro_output(raw_ac)
                astro_score = float(nac.get("astro_hot", astro_score))
                bias = str(nac.get("bias", bias))
                astro_detail = nac.get("detail")
            except Exception:
                bias = "Mixed"
    except Exception:
        # keep runnable even without swisseph
        astro_score = 50.0
        bias = "Mixed"
        lons = None

    # ===== ANALOG (v2: price + astro matching, with fallback to v1) =====
    analog_score = 50.0
    active_analog_year = None
    analog_years = ""
    analog_window = ""
    analog_quality = "Weak"
    analog_forecast_path = None
    
    try:
        # Prepare price_df for analog engine
        dfx_analog = df.dropna(subset=["Date", "Adj Close", "Close"]).copy()
        dfx_analog["date"] = _pd.to_datetime(dfx_analog["Date"]).dt.normalize()
        dfx_analog["close"] = dfx_analog["Adj Close"].fillna(dfx_analog["Close"]).astype(float)
        price_df_analog = dfx_analog[["date", "close"]].copy()
        
        # Build astro_features_df from lons (planet longitudes)
        # lons is now available from above astro section
        astro_features_df = None
        if lons is not None and not lons.empty:
            astro_features_df = lons.copy()
            astro_features_df = astro_features_df.rename(columns={"Date": "date"})
            astro_features_df["date"] = _pd.to_datetime(astro_features_df["date"]).dt.normalize()
        
        # Call v2 if we have astro features, otherwise fall back to v1
        analog_res = None
        if astro_features_df is not None and not astro_features_df.empty:
            try:
                analog_res = find_best_analog_year_with_astro(
                    price_df=price_df_analog,
                    astro_features_df=astro_features_df,
                    today=_pd.to_datetime(dfx_analog["Date"].max()),
                    lookback_days=cfg.lookback_days,
                    min_year=1980,
                    doy_radius=10,
                    w_price=0.7,
                    w_astro=0.3,
                )
            except Exception as e_v2:
                # V2 failed, will use V1 below
                pass
        
        # Fall back to v1 if v2 didn't work
        if analog_res is None or analog_res["active_year"] is None:
            analog_res = find_best_analog_year(
                price_df=price_df_analog,
                today=_pd.to_datetime(dfx_analog["Date"].max()),
                lookback_days=cfg.lookback_days,
                min_year=1980,
                doy_radius=10,
            )
        
        if analog_res["active_year"] is not None:
            active_analog_year = analog_res["active_year"]
            top_years = analog_res["top_years"]
            scores_df = analog_res["scores"]
            
            # Score mapping: best_score range roughly -0.5 to +1.5
            # Map to 0-100 scale
            if "best_score" in scores_df.columns:
                best_score = float(scores_df["best_score"].iloc[0])
                analog_score = float(np.clip(50 + best_score * 40, 0, 100))
            else:
                analog_score = 50.0
            
            # Quality classification
            analog_quality = classify_analog_quality(scores_df)
            
            # Format top years
            analog_years = ", ".join([str(y) for y in top_years])
            
            # Build forecast path for UI display
            try:
                analog_forecast_path = build_analog_forecast_path(
                    price_df=price_df_analog,
                    scores=scores_df,
                    active_year=active_analog_year,
                    forecast_days=60,
                )
            except Exception as e_path:
                pass
            
            # Window label
            try:
                current_doy = int(_pd.to_datetime(df["Date"]).dt.dayofyear.iloc[-1])
                analog_window = f"DOY {int(cfg.lookback_days)} ending near DOY {current_doy}"
            except Exception:
                analog_window = ""
        else:
            analog_score = 30.0
            analog_quality = "Weak"
            analog_years = ""
            analog_window = ""
    except Exception as e_analog:
        # Fallback: use old best_year_analogs if new engine fails
        try:
            analogs_old = best_year_analogs(df, lookback_days=cfg.lookback_days, top_n=5)
            if analogs_old:
                best_year, best_dist = analogs_old[0]
                analog_score = float(np.clip(100 * np.exp(-best_dist / 0.15), 0, 100))
                active_analog_year = int(best_year)
                analog_years = ", ".join([f"{y}({d:.3f})" for y, d in analogs_old])
                if best_dist < 0.06:
                    analog_quality = "Strong"
                elif best_dist < 0.12:
                    analog_quality = "Medium"
                else:
                    analog_quality = "Weak"
        except Exception:
            pass
        analog_score = float(np.clip(analog_score, 0, 100))

    # mtf
    cycles = fit_cycles(piv, list(cfg.cycle_lengths), tol_days=cfg.turn_tolerance_days)
    if cycles:
        top = cycles[0]
        mtf_score = float(np.clip(top.score * (0.5 + 0.5*top.stability) * (1.0 - 0.4*top.inversion_rate), 0, 100))
        cycle_len = top.length
        next_turn = f"{top.next_turn_start.date()}..{top.next_turn_end.date()}"
    else:
        mtf_score = 50.0
        cycle_len = None
        next_turn = ""

    # DaysToTurn (from today to start of NextTurnWindow)
    days_to_turn = None
    try:
        start_date = None
        debug_info = f"next_turn type: {type(next_turn).__name__}, value: {repr(next_turn)[:100]}"

        if isinstance(next_turn, str) and ".." in next_turn:
            start_date = _pd.to_datetime(next_turn.split("..")[0])
            debug_info += " → parsed from range string"

        elif isinstance(next_turn, (list, tuple)) and len(next_turn) >= 1:
            start_date = _pd.to_datetime(next_turn[0])
            debug_info += f" → parsed from list/tuple (len={len(next_turn)})"

        elif isinstance(next_turn, dict) and "start" in next_turn:
            start_date = _pd.to_datetime(next_turn["start"])
            debug_info += f" → parsed from dict key 'start'"

        # Try to extract from dict even if 'start' key missing
        if start_date is None and isinstance(next_turn, dict):
            for key in ["start_date", "begin", "date", "from"]:
                if key in next_turn:
                    try:
                        start_date = _pd.to_datetime(next_turn[key])
                        debug_info += f" → parsed from dict key '{key}'"
                        break
                    except Exception:
                        pass

        if start_date is not None:
            today = _pd.Timestamp.utcnow().normalize()
            start_norm = start_date.normalize()
            days_to_turn = int((start_norm - today).days)
            debug_info += f" → days_to_turn={days_to_turn} (start={start_norm.date()}, today={today.date()})"
        else:
            debug_info += " → no start_date found (days_to_turn=None)"
    except Exception as e:
        days_to_turn = None
        debug_info = f"Exception parsing DaysToTurn: {e}"

    # Urgency boost: if next turn is imminent, give a modest boost to mtf
    try:
        if cycles and hasattr(top, "next_turn_start") and top.next_turn_start is not None:
            days_until = (_pd.to_datetime(top.next_turn_start).normalize().date() - _pd.Timestamp.utcnow().normalize().date()).days
            if days_until >= 0 and days_until <= 14:
                urgency = float(np.clip((14 - days_until) / 14.0, 0.0, 1.0))
                # up to +15% boost when very near
                mtf_score = float(np.clip(mtf_score * (1.0 + 0.15 * urgency), 0, 100))
    except Exception:
        pass
    
    # Compute next turn window with astro adjustment to MTF-based forecast (if astro was successful)
    try:
        if cycle_len is not None and piv is not None and len(piv) > 0 and astro_events_df is not None and not astro_events_df.empty:
            last_pivot_date = _pd.to_datetime(piv["Date"].max()) if "Date" in piv.columns else _pd.Timestamp.now()
            a_cfg = AstroEngineConfig(
                pivot_window=int(cfg.turn_tolerance_days) + 1,
                smear_back=1,
                smear_fwd=4,
            )
            # Get astro_bias from astro_res if available
            astro_bias_series = astro_res.daily["astro_bias"] if astro_res is not None else None
            ntw = compute_next_turn_window(
                last_pivot_date=last_pivot_date,
                cycle_days=cycle_len,
                astro_events_df=astro_events_df,
                config=a_cfg,
                base_window_radius=3,
                search_radius=5,
                astro_turn_bias=astro_bias_series,  # pass daily astro_bias
                pivots_df=piv,  # pass pivot table for structure inference
            )
            # Update next_turn with astro-adjusted forecast
            next_turn = f"{ntw.start.date()}..{ntw.end.date()}"
    except Exception as e_ntw:
        # If forecast adjustment fails, keep the original MTF-based next_turn
        pass

    # structure/regime
    struct = _structure_score(df, cfg.lookback_days)

    # dynamiske vekter: når analog er weak, bruk mer astro+mtf (per user request)
    if analog_quality == "Weak":
        w_mtf, w_analog, w_astro, w_struct = 0.40, 0.15, 0.25, 0.20
    elif analog_quality == "Medium":
        w_mtf, w_analog, w_astro, w_struct = 0.35, 0.25, 0.20, 0.20
    else:  # Strong
        w_mtf, w_analog, w_astro, w_struct = 0.30, 0.35, 0.15, 0.20

    total = (
        w_mtf * mtf_score +
        w_analog * analog_score +
        w_astro * astro_score +
        w_struct * struct
    )

    # --- Returns / Relative strength vs QQQ ---
    dfx = df.dropna(subset=["Adj Close", "Close", "Date"]).copy()
    dfx["Date"] = _pd.to_datetime(dfx["Date"]).dt.normalize()
    px = dfx["Adj Close"].fillna(dfx["Close"]).astype(float)

    ret20 = float(px.pct_change(20).iloc[-1]) if len(px) > 121 else float("nan")
    ret60 = float(px.pct_change(60).iloc[-1]) if len(px) > 181 else float("nan")
    ret120 = float(px.pct_change(120).iloc[-1]) if len(px) > 241 else float("nan")

    # pick benchmark: prefer explicit cfg.benchmark, else try mapping, fallback QQQ
    bench_ticker = getattr(cfg, "benchmark", None) or ""
    if not bench_ticker:
        try:
            uni = str(cfg.universe).lower()
        except Exception:
            uni = ""
        try:
            for k, v in (cfg.benchmark_by_universe or {}).items():
                if k in uni:
                    bench_ticker = v
                    break
        except Exception:
            bench_ticker = "QQQ"
    if not bench_ticker:
        bench_ticker = "QQQ"

    bench = get_benchmark_returns(bench_ticker, years=cfg.years, refresh=False)
    last_date = dfx["Date"].iloc[-1]
    brow = bench[bench["Date"] <= last_date].tail(1)

    if len(brow) == 1:
        b20 = float(brow["Ret20"].iloc[0])
        b60 = float(brow["Ret60"].iloc[0])
        b120 = float(brow["Ret120"].iloc[0])
    else:
        b20 = b60 = b120 = float("nan")

    rel20 = ret20 - b20 if (ret20 == ret20 and b20 == b20) else float("nan")
    rel60 = ret60 - b60 if (ret60 == ret60 and b60 == b60) else float("nan")
    rel120 = ret120 - b120 if (ret120 == ret120 and b120 == b120) else float("nan")

    # --- Sector/industry ---
    meta = get_ticker_meta(ticker, refresh=False)
    sector = meta.get("sector", "Unknown")
    industry = meta.get("industry", "Unknown")

    # --- Phase classification ---
    from .phase import classify_phase
    phase_label = "Unknown"
    phase_pos = None
    drawdown_ath = None
    try:
        phase_info = classify_phase(df, lookback_years=10, cycle_start_year=2020)
        phase_label = phase_info["PhaseLabel"]
        phase_pos = round(phase_info["PhasePos"] * 100, 1) if phase_info["PhasePos"] == phase_info["PhasePos"] else None
        drawdown_ath = round(phase_info["DrawdownFromATH"], 1) if phase_info["DrawdownFromATH"] == phase_info["DrawdownFromATH"] else None
    except Exception:
        pass

    # --- Investment Score ---
    from .investment import compute_investment_score
    investment_score = None
    investment_rating = "N/A"
    analog_year_label = "Neutral"
    
    try:
        inv_result = compute_investment_score(
            phase_label=phase_label,
            phase_pos=phase_pos / 100.0 if phase_pos is not None else None,  # convert back to 0-1
            drawdown_ath=drawdown_ath,
            mtf_score=mtf_score,
            astro_score=astro_score,
            analog_year=active_analog_year,
            analog_quality=analog_quality,
            next_turn_bias=bias,
        )
        investment_score = inv_result["InvestmentScore"]
        investment_rating = inv_result["InvestmentRating"]
        analog_year_label = inv_result["AnalogYearLabel"]
    except Exception:
        pass

    return TickerScore(
        ticker=ticker,
        total=float(total),
        mtf=float(mtf_score),
        analog=float(analog_score),
        astro=float(astro_score),
        structure=float(struct),
        cycle_len=cycle_len,
        next_turn=next_turn,
        bias=bias,
        analog_years=analog_years,
        active_analog_year=active_analog_year,
        analog_window=analog_window,
        analog_quality=analog_quality,
        sector=sector,
        industry=industry,
        ret20=ret20,
        ret60=ret60,
        ret120=ret120,
        rel20=rel20,
        rel60=rel60,
        rel120=rel120,
        days_to_turn=days_to_turn,
        astro_detail=astro_detail,
        phase_label=phase_label,
        phase_pos=phase_pos,
        drawdown_ath=drawdown_ath,
        investment_score=investment_score,
        investment_rating=investment_rating,
        analog_year_label=analog_year_label,
        _debug_days_to_turn=debug_info,
    )
