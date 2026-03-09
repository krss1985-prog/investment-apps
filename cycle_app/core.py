from __future__ import annotations
import os
import pandas as _pd
import streamlit as st

from .config import AppConfig
from .tickers import get_universe
from cycle_app.data import get_price as fetch_price
from cycle_app.data import get_benchmark_returns as fetch_bench
from cycle_app.scoring import score_ticker as run_score
from cycle_app.astro import (
    planet_longitudes,
    astro_combo_scores_for_date,
    build_ephemeris_df,
    astro_pivot_confluence as old_astro_pivot_confluence,
    _angdiff,
    _best_aspect_closeness,
)
from cycle_app.astro_engine import astro_pivot_confluence_v1, AstroConfig as AstroEngineConfig
from cycle_app.pivots import detect_pivots
from cycle_app.phase import classify_phase

def _to_df(scores):
    if not scores:
        return _pd.DataFrame(
            columns=[
                "Ticker",
                "InvestmentScore",
                "InvestmentRating",
                "Total",
                "MTF",
                "Analog",
                "Astro",
                "Structure",
                "Sector",
                "Industry",
                "PhaseLabel",
                "PhasePos",
                "DrawdownATH",
                "AnalogYearLabel",
                "Ret20",
                "Ret60",
                "Ret120",
                "Rel20_vs_Bench",
                "Rel60_vs_Bench",
                "Rel120_vs_Bench",
                "CycleDays",
                "NextTurnWindow",
                "TurnBias",
                "ActiveAnalogYear",
                "AnalogWindow",
                "AnalogTop5",
                "AnalogYears",
                "AnalogQuality",
            ]
        )

    rows = []
    for s in scores:
        rows.append({
            "Ticker": s.ticker,
            "InvestmentScore": getattr(s, "investment_score", None),
            "InvestmentRating": getattr(s, "investment_rating", "N/A"),
            "Total": round(s.total, 2),
            "MTF": round(s.mtf, 2),
            "Analog": round(s.analog, 2),
            "Astro": round(s.astro, 2),
            "Structure": round(s.structure, 2),
            "Sector": getattr(s, "sector", "Unknown"),
            "Industry": getattr(s, "industry", "Unknown"),
            "PhaseLabel": getattr(s, "phase_label", "Unknown"),
            "PhasePos": getattr(s, "phase_pos", None),
            "DrawdownATH": getattr(s, "drawdown_ath", None),
            "AnalogYearLabel": getattr(s, "analog_year_label", "Neutral"),
            "Ret20": round(s.ret20*100,2) if getattr(s, "ret20", None)==getattr(s, "ret20", None) else None,
            "Ret60": round(s.ret60*100,2) if getattr(s, "ret60", None)==getattr(s, "ret60", None) else None,
            "Ret120": round(s.ret120*100,2) if getattr(s, "ret120", None)==getattr(s, "ret120", None) else None,
            "Rel20_vs_Bench": round(s.rel20*100,2) if getattr(s, "rel20", None)==getattr(s, "rel20", None) else None,
            "Rel60_vs_Bench": round(s.rel60*100,2) if getattr(s, "rel60", None)==getattr(s, "rel60", None) else None,
            "Rel120_vs_Bench": round(s.rel120*100,2) if getattr(s, "rel120", None)==getattr(s, "rel120", None) else None,
            "CycleDays": s.cycle_len,
            "NextTurnWindow": s.next_turn,
            "TurnBias": s.bias,
            "ActiveAnalogYear": getattr(s, "active_analog_year", None),
            "AnalogWindow": getattr(s, "analog_window", ""),
            "AnalogTop5": getattr(s, "analog_years", ""),
            "AnalogYears": s.analog_years,
            "AnalogQuality": getattr(s, "analog_quality", ""),
            "DaysToTurn": getattr(s, "days_to_turn", None),
        })

    df = _pd.DataFrame(rows)

    if "Total" in df.columns:
        df = df.sort_values("Total", ascending=False)

    return df.reset_index(drop=True)

def run_app():
    st.set_page_config(page_title="Cycle MVP (Astro) — SPX + NDX", layout="wide")
    st.title("Cycle MVP (Daily) — SPX + Nasdaq-100 — with Astro Confluence")

    # Initialize session state for persistent data
    if "df_scores" not in st.session_state:
        st.session_state.df_scores = _pd.DataFrame()
    if "last_universe" not in st.session_state:
        st.session_state.last_universe = "sp500+ndx100"

    cfg = AppConfig()

    with st.sidebar:
        st.header("Settings")
        universe = st.selectbox("Universe", ["sp500+ndx100","sp500","ndx100","russell2000","russell1000","obx"], index=0)
        years = st.slider("History (years)", 5, 50, cfg.years)
        lookback = st.slider("Lookback (days)", 60, 360, cfg.lookback_days, step=10)
        tol = st.slider("Turn tolerance (days)", 1, 7, cfg.turn_tolerance_days)
        pivot_order = st.slider("Pivot sensitivity (order)", 3, 15, cfg.pivot_order)
        max_tickers = st.slider("Max tickers to process (for speed)", 25, 600, 150, step=25)
        refresh = st.checkbox("Refresh price cache (RECOMMENDED for accurate data)", value=True)
        run_btn = st.button("Run ranking", type="primary")

        st.markdown("---")
        st.subheader("Astro")
        orb = st.slider("Aspect orb (deg)", 1.0, 5.0, float(cfg.aspect_orb_deg), step=0.5)
        st.caption("If astro seems flat at 50, install pyswisseph and restart.")

    cfg.universe = universe
    cfg.years = years
    cfg.lookback_days = lookback
    cfg.turn_tolerance_days = tol
    cfg.pivot_order = pivot_order
    cfg.aspect_orb_deg = orb

    # set benchmark according to chosen universe (fallbacks)
    try:
        u = str(cfg.universe).lower()
    except Exception:
        u = ""
    if u in ("russell2000","rut","r2k","iwm"):
        cfg.benchmark = "IWM"
    elif u in ("russell1000","r1k","iwb"):
        cfg.benchmark = "IWB"
    elif u in ("obx","oslo","osebx","norway"):
        # try OSEBX proxy; fallback to EQNR.OL if OSEBX not available
        cfg.benchmark = "OSEBX.OL"
    else:
        cfg.benchmark = "QQQ"

    if run_btn:
        # handle Russell 2000 screener specially
        u0 = str(cfg.universe).lower()
        if u0 in ("russell2000","rut","r2k","iwm"):
            cand_path = os.path.join("data_cache","tickers","russell2000_candidates.csv")
            if os.path.exists(cand_path):
                try:
                    cdf = _pd.read_csv(cand_path)
                    cand_list = cdf[cdf.columns[0]].astype(str).str.strip().tolist()
                except Exception:
                    cand_list = get_universe(cfg.universe)
            else:
                cand_list = get_universe(cfg.universe)

            st.markdown("## Russell 2000 — Candidate Screener (Top Liquid)")
            st.write(f"Screening {len(cand_list)} candidates (years=10)...")

            screener_rows = []
            for t in cand_list:
                try:
                    pdf = fetch_price(t, years=10, refresh=refresh)
                    pdf = pdf.dropna(subset=["Close","Volume"]).copy()
                    if pdf.empty:
                        continue
                    pdf["DollarVol"] = pdf["Close"].astype(float) * pdf["Volume"].astype(float)
                    tail = pdf.tail(60)
                    if len(tail) < 20:
                        continue
                    price = float(tail["Close"].iloc[-1])
                    vol_med = float(tail["Volume"].median())
                    dvol_med = float(tail["DollarVol"].median())
                    screener_rows.append({"Ticker": t, "price": price, "vol_med": vol_med, "dvol_med": dvol_med})
                except Exception:
                    continue

            screener_df = _pd.DataFrame(screener_rows)
            if not screener_df.empty:
                screener_df = screener_df[(screener_df["price"] > 2.0) & (screener_df["vol_med"] >= 300000) & (screener_df["dvol_med"] >= 1e7)]
                screener_df = screener_df.sort_values("dvol_med", ascending=False).head(200).reset_index(drop=True)
            else:
                screener_df = _pd.DataFrame(columns=["Ticker","price","vol_med","dvol_med"]) 

            st.dataframe(screener_df, use_container_width=True, height=300)

            # Gunners view
            bench_df = fetch_bench(cfg.benchmark or "IWM", years=cfg.years, refresh=False)
            gun_rows = []
            for i, row in screener_df.iterrows():
                t = row["Ticker"]
                try:
                    pdf = fetch_price(t, years=10, refresh=False)
                    pdf = pdf.dropna(subset=["Adj Close","Close"]).copy()
                    px = pdf["Adj Close"].fillna(pdf["Close"]).astype(float)
                    if len(px) < 60:
                        continue
                    ret20 = float(px.pct_change(20).iloc[-1])
                    ret60 = float(px.pct_change(60).iloc[-1])
                    ret252 = float(px.pct_change(252).iloc[-1]) if len(px) > 260 else float('nan')
                    mom12_1 = ret252 - ret20 if ret252==ret252 else float('nan')
                    last_date = _pd.to_datetime(pdf["Date"]).dt.normalize().iloc[-1]
                    brow = bench_df[bench_df["Date"] <= last_date].tail(1)
                    b60 = float(brow["Ret60"].iloc[0]) if len(brow) else float('nan')
                    rel60 = ret60 - b60 if (ret60==ret60 and b60==b60) else float('nan')
                    
                    # Phase classification
                    phase_info = classify_phase(pdf, lookback_years=10, cycle_start_year=2020)
                    
                    gun_rows.append({
                        "Ticker": t, 
                        "Ret20": ret20*100, 
                        "Ret60": ret60*100, 
                        "Mom12_1": mom12_1*100, 
                        "Rel60_vs_Bench": rel60*100, 
                        "dvol_med": row.get("dvol_med", 0),
                        "PhaseLabel": phase_info["PhaseLabel"],
                        "PhasePos": round(phase_info["PhasePos"] * 100, 1) if phase_info["PhasePos"] == phase_info["PhasePos"] else None,
                        "DrawdownATH": round(phase_info["DrawdownFromATH"], 1) if phase_info["DrawdownFromATH"] == phase_info["DrawdownFromATH"] else None,
                    })
                except Exception:
                    continue

            gun_df = _pd.DataFrame(gun_rows)
            if not gun_df.empty:
                import numpy as _np
                gun_df["GunnerScore"] = (
                    0.55*gun_df["Rel60_vs_Bench"].fillna(-999) +
                    0.25*gun_df["Ret20"].fillna(-999) +
                    0.10*gun_df["Mom12_1"].fillna(-999) +
                    0.10*_np.log10(gun_df["dvol_med"].clip(lower=1))
                )
                gun_df = gun_df.sort_values("GunnerScore", ascending=False).reset_index(drop=True)
            
            # Phase-based views
            st.markdown("## Small-cap Gunners — Phase Views")
            
            phase_view = st.radio(
                "Filter by phase",
                ["All", "Bottom (Investment)", "Mid (Momentum)", "ATH (Risk Zone)", "Short-kandidater"],
                index=0,
                horizontal=True,
                key="gunner_phase_view"
            )
            
            display_df = gun_df.copy() if not gun_df.empty else _pd.DataFrame()
            
            if not display_df.empty:
                if phase_view == "Bottom (Investment)":
                    display_df = display_df[display_df["PhaseLabel"] == "Bottom"]
                    display_df = display_df.sort_values("GunnerScore", ascending=False)
                    st.info(f"🔵 **Bottom Phase**: {len(display_df)} deep discount aksjer, potensielt sterke investeringskandidater for 12-36 mnd hold")
                elif phase_view == "Mid (Momentum)":
                    display_df = display_df[display_df["PhaseLabel"] == "Mid"]
                    display_df = display_df.sort_values("GunnerScore", ascending=False)
                    st.info(f"🟢 **Mid-Range**: {len(display_df)} momentum/swing kandidater, ikke billig men kan ha momentum")
                elif phase_view == "ATH (Risk Zone)":
                    display_df = display_df[display_df["PhaseLabel"] == "ATH"]
                    display_df = display_df.sort_values("DrawdownATH", ascending=False)
                    st.warning(f"🔴 **ATH Zone**: {len(display_df)} høy risiko, potensielle topp-kandidater, vurder profit-taking/hedging")
                elif phase_view == "Short-kandidater":
                    # Filter for short candidates: ATH, low GunnerScore, near ATH
                    mask = (
                        (display_df["PhaseLabel"] == "ATH") &
                        (display_df["GunnerScore"] < 0) &  # Negative gunner score = weak
                        (display_df["DrawdownATH"] >= -15)
                    )
                    display_df = display_df[mask]
                    display_df = display_df.sort_values(["DrawdownATH", "GunnerScore"], ascending=[False, True])
                    st.error(f"📉 **Short-kandidater**: {len(display_df)} small-cap gunners ved ATH med svak performance")
                    if len(display_df) > 0:
                        st.caption("**Kriterier**: PhaseLabel=ATH, GunnerScore<0, DrawdownATH≥-15%")
                else:
                    st.info(f"📊 **All Gunners**: {len(display_df)} totalt")
            
            st.markdown(f"### Top 50 Gunners — {phase_view}")
            st.dataframe(display_df.head(50), use_container_width=True, height=400)

            # Small-cap Risk Regime
            try:
                from cycle_app.regime import smallcap_risk_regime
                st.markdown("## Small-Cap Risk Regime (IWM vs SPY)")
                reg = smallcap_risk_regime(years=cfg.years, refresh=False)
                st.write(reg)
            except Exception as _:
                pass

            # Run full cycle rank on top gunners
            topN = st.slider("How many gunners to run full cycle rank on", 20, 80, 50, 5)
            use_gunners_only = st.checkbox("Run full cycle ranking on gunners only", value=True)
            if use_gunners_only and (not gun_df.empty):
                syms = gun_df.head(topN)["Ticker"].tolist()[:max_tickers]
            else:
                use_top200 = st.checkbox("Use Top200 as universe for full cycle ranking", value=True)
                if use_top200 and not screener_df.empty:
                    syms = screener_df["Ticker"].tolist()[:max_tickers]
                else:
                    syms = get_universe(cfg.universe)[:max_tickers]
        else:
            syms = get_universe(cfg.universe)[:max_tickers]

        st.write(f"Processing {len(syms)} tickers…")
        prog = st.progress(0)
        scores = []
        errors = 0
        price_map = {}  # For enhance_scores
        volume_map = {}  # For enhance_scores
        pivot_map = {}  # For enhance_scores
        
        for i, t in enumerate(syms, start=1):
            try:
                df = fetch_price(t, years=cfg.years, refresh=refresh)
                # ensure Date is datetime
                df["Date"] = _pd.to_datetime(df["Date"])
                
                # Store price data for enhancement
                price_df = df.dropna(subset=["Date", "Adj Close", "Close"]).copy()
                price_df["date"] = _pd.to_datetime(price_df["Date"]).dt.normalize()
                price_df["close"] = price_df["Adj Close"].fillna(price_df["Close"]).astype(float)
                price_map[t] = price_df[["date", "close"]].copy()
                
                # Store volume data
                if "Volume" in df.columns:
                    vol_df = df.dropna(subset=["Date", "Volume"]).copy()
                    vol_df["date"] = _pd.to_datetime(vol_df["Date"]).dt.normalize()
                    vol_df["volume"] = vol_df["Volume"].astype(float)
                    volume_map[t] = vol_df[["date", "volume"]].copy()
                
                # Store pivots for triad analysis
                from cycle_app.pivots import detect_pivots
                pivots = detect_pivots(df, order=cfg.pivot_order, min_sep=cfg.min_pivot_separation)
                if not pivots.empty and "Date" in pivots.columns:
                    pivot_map[t] = _pd.to_datetime(pivots["Date"]).tolist()
                
                scores.append(run_score(df, t, cfg))
            except Exception as e:
                errors += 1
                st.warning(f"{t} failed: {e}")
            prog.progress(i/len(syms))
        df_scores = _to_df(scores)
        
        # Save to session state
        st.session_state.df_scores = df_scores
        st.session_state.last_universe = cfg.universe
        
        # Enhance scores with advanced metrics
        if not df_scores.empty:
            try:
                st.write("Enhancing scores with regime, TF confluence, vol/liquidity...")
                from cycle_app.enhance_scores import enhance_scores
                from cycle_app.phase import classify_phase as phase_func
                
                # Fetch market indicators for regime
                try:
                    spx_df = fetch_price("SPY", years=5, refresh=False)
                    spx_df = spx_df.dropna(subset=["Date", "Close"]).copy()
                    spx_df["date"] = _pd.to_datetime(spx_df["Date"]).dt.normalize()
                    spx_df["close"] = spx_df["Close"].astype(float)
                    spx_df = spx_df[["date", "close"]].copy()
                except Exception:
                    spx_df = _pd.DataFrame(columns=["date", "close"])
                
                try:
                    vix_df = fetch_price("^VIX", years=5, refresh=False)
                    vix_df = vix_df.dropna(subset=["Date", "Close"]).copy()
                    vix_df["date"] = _pd.to_datetime(vix_df["Date"]).dt.normalize()
                    vix_df["close"] = vix_df["Close"].astype(float)
                    vix_df = vix_df[["date", "close"]].copy()
                except Exception:
                    vix_df = _pd.DataFrame(columns=["date", "close"])
                
                try:
                    hyg_df = fetch_price("HYG", years=5, refresh=False)
                    hyg_df = hyg_df.dropna(subset=["Date", "Close"]).copy()
                    hyg_df["date"] = _pd.to_datetime(hyg_df["Date"]).dt.normalize()
                    hyg_df["close"] = hyg_df["Close"].astype(float)
                    hyg_df = hyg_df[["date", "close"]].copy()
                except Exception:
                    hyg_df = _pd.DataFrame(columns=["date", "close"])
                
                try:
                    tlt_df = fetch_price("TLT", years=5, refresh=False)
                    tlt_df = tlt_df.dropna(subset=["Date", "Close"]).copy()
                    tlt_df["date"] = _pd.to_datetime(tlt_df["Date"]).dt.normalize()
                    tlt_df["close"] = tlt_df["Close"].astype(float)
                    tlt_df = tlt_df[["date", "close"]].copy()
                except Exception:
                    tlt_df = _pd.DataFrame(columns=["date", "close"])
                
                # Astro_all placeholder (empty for now - can be populated later)
                astro_all = _pd.DataFrame(columns=["ticker", "date", "bull_score", "bear_score", "astro_score", "astro_bias"])
                
                # Run enhancement
                df_scores = enhance_scores(
                    scores_df=df_scores,
                    price_map=price_map,
                    volume_map=volume_map,
                    pivot_map=pivot_map,
                    astro_all=astro_all,
                    spx_df=spx_df,
                    vix_df=vix_df,
                    hyg_df=hyg_df,
                    tlt_df=tlt_df,
                    classify_phase_func=phase_func,
                )
                st.success("✅ Enhanced with Regime, TF Confluence, Vol/Liquidity, Options, Triad")
                
                # Tag universe groups (SPX/NDX/RUT)
                try:
                    from universe_loader import tag_universe_groups
                    df_scores = tag_universe_groups(df_scores)
                    st.success("✅ Tagged universe groups (SPX/NDX/RUT)")
                except Exception as e:
                    st.warning(f"⚠️ Universe tagging failed: {e}")
            except Exception as e:
                st.warning(f"⚠️ Enhancement failed: {e}")
        
        st.success(f"Done. Scored {len(scores)} tickers. Errors: {errors}")
        
        # Save updated df_scores to session state after enhancement and sorting
        st.session_state.df_scores = df_scores

    # ======================================================================
    # UI SECTION: Always show, regardless of run_btn
    # ======================================================================
    
    # Use session state df_scores for display
    df_scores = st.session_state.df_scores
    
    if not df_scores.empty:
        # Sorting options
        st.markdown("### Sorting")
        sort_col1, sort_col2 = st.columns(2)
        with sort_col1:
            sort_by = st.selectbox(
                "Sort by",
                ["InvestmentScore", "DaysToTurn", "Total", "PhasePos", "Rel60_vs_Bench"],
                index=0,
                key="main_sort_by"
            )
        with sort_col2:
            sort_order = st.radio("Order", ["Descending", "Ascending"], index=0, horizontal=True, key="main_sort_order")
        
        # Apply sorting
        try:
            if sort_by in df_scores.columns:
                ascending = (sort_order == "Ascending")
                df_scores = df_scores.sort_values(sort_by, ascending=ascending, na_position="last")
        except Exception:
            pass
        
        # Display Regime Banner if available
        if "Regime" in df_scores.columns:
            regime = df_scores["Regime"].iloc[0] if df_scores["Regime"].notna().any() else "Unknown"
            regime_score = df_scores["RegimeScore"].iloc[0] if "RegimeScore" in df_scores.columns and df_scores["RegimeScore"].notna().any() else 0.0
            
            if regime == "RiskOn":
                st.success(f"🟢 **Global Regime: {regime}** (score: {regime_score:+.1f}) — Market conditions favor long positions")
            elif regime == "RiskOff":
                st.error(f"🔴 **Global Regime: {regime}** (score: {regime_score:+.1f}) — Market conditions favor defensive positioning")
            else:
                st.info(f"🟡 **Global Regime: {regime}** (score: {regime_score:+.1f}) — Mixed market conditions")
        
        # Phase-based filtering for main ranking
        if "PhaseLabel" in df_scores.columns:
            # Check if we have valid phase data
            has_phase_data = df_scores["PhaseLabel"].notna().any() and (df_scores["PhaseLabel"] != "Unknown").any()
            
            if has_phase_data:
                st.markdown("## 📊 Cycle Ranking — Investment Mode")
                
                # Option to use percentile-based ratings
                use_percentile = st.checkbox(
                    "Bruk percentil-baserte ratings (anbefalt når hele markedet er oversolgt/overkjøpt)",
                    value=False,
                    help="Percentil-ratings: Topp 20% = Strong Buy, neste 20% = Buy, etc. Mer robust i ekstreme markeder."
                )
                
                if use_percentile and "InvestmentScore" in df_scores.columns:
                    from cycle_app.percentile_rating import compute_percentile_rating
                    df_scores = compute_percentile_rating(df_scores, score_col="InvestmentScore")
                    # Use percentile rating for display
                    if "PercentileRating" in df_scores.columns:
                        df_scores["DisplayRating"] = df_scores["PercentileRating"]
                        st.caption("📊 Bruker percentil-baserte ratings (relativ til universet)")
                else:
                    df_scores["DisplayRating"] = df_scores["InvestmentRating"]
                
                # Display investment score distribution
                rating_col = "DisplayRating" if "DisplayRating" in df_scores.columns else "InvestmentRating"
                if rating_col in df_scores.columns and df_scores[rating_col].notna().any():
                    col1, col2, col3, col4, col5 = st.columns(5)
                    strong_buy = len(df_scores[df_scores[rating_col] == "Strong Buy"])
                    buy = len(df_scores[df_scores[rating_col] == "Buy"])
                    hold = len(df_scores[df_scores[rating_col] == "Hold"])
                    avoid = len(df_scores[df_scores[rating_col] == "Avoid"])
                    strong_avoid = len(df_scores[df_scores[rating_col] == "Strong Avoid"])
                    
                    with col1:
                        st.metric("Strong Buy", strong_buy)
                    with col2:
                        st.metric("Buy", buy)
                    with col3:
                        st.metric("Hold", hold)
                    with col4:
                        st.metric("Avoid", avoid)
                    with col5:
                        st.metric("Strong Avoid", strong_avoid)
                
                main_phase_view = st.radio(
                    "Investment view",
                    ["All Tickers", "Bottom Phase (Value/Investment)", "Mid Phase (Momentum)", "ATH Phase (Risk Management)", "Short-kandidater (ATH + Lav Kvalitet)"],
                    index=0,
                    horizontal=True,
                    key="main_phase_view"
                )
                
                display_main_df = df_scores.copy()
                
                if main_phase_view == "Bottom Phase (Value/Investment)":
                    display_main_df = display_main_df[display_main_df["PhaseLabel"] == "Bottom"]
                    # Sort by InvestmentScore descending
                    display_main_df = display_main_df.sort_values("InvestmentScore", ascending=False, na_position="last")
                    st.info(f"🔵 **Bottom Phase**: {len(display_main_df)} aksjer på deep discount, ideelle for langsiktig investering (12-36 mnd)")
                
                elif main_phase_view == "Mid Phase (Momentum)":
                    display_main_df = display_main_df[display_main_df["PhaseLabel"] == "Mid"]
                    # Sort by InvestmentScore descending
                    display_main_df = display_main_df.sort_values("InvestmentScore", ascending=False, na_position="last")
                    st.info(f"🟢 **Mid-Range**: {len(display_main_df)} momentum-aksjer, ikke på bunnen men kan ha sterkt momentum")
                
                elif main_phase_view == "ATH Phase (Risk Management)":
                    display_main_df = display_main_df[display_main_df["PhaseLabel"] == "ATH"]
                    # Sort by DrawdownATH (least negative = closest to ATH), then InvestmentScore
                    display_main_df = display_main_df.sort_values(["DrawdownATH", "InvestmentScore"], ascending=[False, True], na_position="last")
                    st.warning(f"🔴 **ATH Zone**: {len(display_main_df)} aksjer nær all-time high, høy risiko — vurder profit-taking eller hedging")
                
                elif main_phase_view == "Short-kandidater (ATH + Lav Kvalitet)":
                    # Filter: ATH phase, low investment score, near ATH
                    mask = (
                        (display_main_df["PhaseLabel"] == "ATH") &
                        (display_main_df["InvestmentScore"] <= 40) &
                        (display_main_df["DrawdownATH"] >= -15)
                    )
                    display_main_df = display_main_df[mask]
                    # Sort: closest to ATH first (least negative drawdown), then lowest InvestmentScore
                    display_main_df = display_main_df.sort_values(["DrawdownATH", "InvestmentScore"], ascending=[False, True], na_position="last")
                    st.error(f"📉 **Short-kandidater**: {len(display_main_df)} aksjer ved ATH med lav kvalitet — potensielle short/hedge kandidater")
                    if len(display_main_df) > 0:
                        st.caption("**Kriterier**: PhaseLabel=ATH, InvestmentScore≤40, DrawdownATH≥-15%")
                
                else:
                    st.info(f"📊 **All Tickers**: {len(display_main_df)} totalt")
                
                # Select columns to display
                base_cols = ["Ticker", "InvestmentScore", "InvestmentRating", "PhaseLabel", "PhasePos", "DrawdownATH"]
                enhanced_cols = []
                
                if "Regime" in display_main_df.columns:
                    enhanced_cols.extend(["Regime", "RegimeScore"])
                if "TFConfluence" in display_main_df.columns:
                    enhanced_cols.append("TFConfluence")
                if "ATR_pct" in display_main_df.columns:
                    enhanced_cols.extend(["ATR_pct", "Tradeable"])
                if "OptionProfile" in display_main_df.columns:
                    enhanced_cols.append("OptionProfile")
                if "CycleTriad" in display_main_df.columns:
                    enhanced_cols.append("CycleTriad")
                if "AstroGlobal" in display_main_df.columns:
                    enhanced_cols.append("AstroGlobal")
                
                perf_cols = ["MTF", "Astro", "Analog", "AnalogYearLabel", "Ret60", "Rel60_vs_Bench"]
                meta_cols = ["Sector", "DaysToTurn", "TurnBias", "Total"]
                
                # Build display columns - only include columns that exist
                show_cols = base_cols + enhanced_cols + perf_cols + meta_cols
                show_cols = [c for c in show_cols if c in display_main_df.columns]
                
                # Show dataframe with selected columns
                st.dataframe(display_main_df[show_cols], use_container_width=True, height=520)
                
                # Sector × Phase Matrix
                if "Sector" in df_scores.columns and "PhaseLabel" in df_scores.columns:
                    with st.expander("📊 Sector × Phase Matrix", expanded=False):
                        try:
                            from cycle_app.enhance_scores import build_sector_phase_matrix
                            matrix = build_sector_phase_matrix(df_scores)
                            if not matrix.empty:
                                st.dataframe(matrix, use_container_width=True)
                            else:
                                st.caption("No sector/phase data available")
                        except Exception as e:
                            st.caption(f"Matrix unavailable: {e}")

            else:
                st.warning("⚠️ Phase-data ikke tilgjengelig. Kjør ranking på nytt for å få phase-klassifisering.")
                st.dataframe(df_scores, use_container_width=True, height=520)
        else:
            st.dataframe(df_scores, use_container_width=True, height=520)

        # export
        out_path = os.path.join("reports", "ranking.csv")
        os.makedirs("reports", exist_ok=True)
        df_scores.to_csv(out_path, index=False)
        st.download_button("Download ranking CSV", data=df_scores.to_csv(index=False), file_name="ranking.csv", mime="text/csv")

        # Ticker inspection tool
        st.markdown("### Inspect a ticker")
        if len(df_scores) > 0:
            choice = st.selectbox("Ticker", df_scores["Ticker"].tolist()[:200], key="ticker_choice_dropdown")
            row = df_scores[df_scores["Ticker"] == choice].iloc[0].to_dict()
            
            # Display key metrics in columns
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.metric("Investment Score", f"{row.get('InvestmentScore', 'N/A'):.1f}" if isinstance(row.get('InvestmentScore'), (int, float)) else "N/A")
                st.metric("Phase", row.get("PhaseLabel", "Unknown"))
            with c2:
                st.metric("Rating", row.get("InvestmentRating", "N/A"))
                st.metric("Phase Pos", f"{row.get('PhasePos', 0):.1f}%" if isinstance(row.get('PhasePos'), (int, float)) else "N/A")
            with c3:
                st.metric("Regime", row.get("Regime", "Unknown"))
                st.metric("TF Confluence", row.get("TFConfluence", "Unknown"))
            with c4:
                st.metric("Option Profile", row.get("OptionProfile", "NoOptions"))
                st.metric("Tradeable", "✅" if row.get("Tradeable") else "❌")
            
            # Additional details in expander
            with st.expander("📋 Full Details", expanded=False):
                st.json(row)

        st.subheader("Inspect a ticker (Debug Mode)")
        
        # Initialize session state for ticker
        if "inspect_ticker" not in st.session_state:
            st.session_state.inspect_ticker = "NVDA"
        
        col1, col2 = st.columns([3, 1])
        with col1:
            ticker_input = st.text_input("Ticker to inspect", value=st.session_state.inspect_ticker, key="ticker_input").upper().strip()
        with col2:
            st.write("")  # spacing
            st.write("")  # spacing
            if st.button("Load Ticker", type="primary"):
                st.session_state.inspect_ticker = ticker_input
                st.rerun()
        
        inspect = st.session_state.inspect_ticker
        debug_astro = st.checkbox("Astro debug (show internals)", value=True)

        if debug_astro and inspect:
            try:
                from cycle_app.data import get_price as _get_price
                px = _get_price(inspect, years=cfg.years, refresh=False)
                px = px.reset_index()
                px["Date"] = _pd.to_datetime(px["Date"]).dt.normalize()
                st.write("✓ Loaded price data")
            except Exception as e:
                st.error(f"Failed to load price: {e}")
                import traceback
                st.write(traceback.format_exc())
                px = None

            if px is not None:
                try:
                    piv = detect_pivots(px, order=cfg.pivot_order, min_sep=cfg.min_pivot_separation)
                    st.write("Pivot count:", 0 if piv is None else len(piv))
                    if piv is not None and len(piv) > 0:
                        st.dataframe(piv.tail(12))
                except Exception as e:
                    st.error(f"Failed to detect pivots: {e}")
                    import traceback
                    st.write(traceback.format_exc())
                    piv = None

                try:
                    # build ephemeris for price date range
                    start = px["Date"].min()
                    end = px["Date"].max()
                    eph = build_ephemeris_df(start, end, planets=list(cfg.planets), time_utc=cfg.astro_time_utc, orb=cfg.aspect_orb_deg)
                    st.write("Ephemeris rows:", len(eph))
                    if len(eph):
                        st.dataframe(eph.tail(5))
                except Exception as e:
                    st.error(f"Failed to build ephemeris: {e}")
                    import traceback
                    st.write(traceback.format_exc())
                    eph = None

                if eph is not None:
                    try:
                        # date overlap check
                        st.write("Price date min/max:", px["Date"].min(), px["Date"].max())
                        st.write("Eph   date min/max:", eph["Date"].min() if len(eph) else None, eph["Date"].max() if len(eph) else None)
                        overlap = set(px["Date"].tail(400)).intersection(set(_pd.to_datetime(eph["Date"]).dt.normalize().tail(400))) if len(eph) else set()
                        st.write("Recent date overlap (last ~400):", len(overlap))
                    except Exception as e:
                        st.error(f"Failed date overlap check: {e}")
                        import traceback
                        st.write(traceback.format_exc())

                # run old astro confluence (feature-based) for reference
                # Legacy: old feature-based astro (disabled for now - pivot motor is active)
                ENABLE_OLD_ASTRO_DEBUG = False

                if ENABLE_OLD_ASTRO_DEBUG:
                    try:
                        raw_astro = old_astro_pivot_confluence(features=eph, pivots=piv, tol_days=cfg.turn_tolerance_days)
                        st.markdown("### Astro output (raw - feature confluence)")
                        st.json(raw_astro)
                        try:
                            from cycle_app.astro import normalize_astro_output
                            norm = normalize_astro_output(raw_astro)
                            st.markdown("### Astro output (normalized)")
                            st.json(norm)
                        except Exception:
                            pass
                    except Exception as e:
                        st.info(f"Old astro confluence unavailable: {e}")

                # Build astro_events_df (pair-aspect events) and call Astro v1 engine
                try:
                    st.markdown("### Building astro events...")
                    # create lons for the same date range
                    dates2 = px["Date"].copy()
                    if len(dates2) > 900:
                        dates2 = dates2.iloc[-900:]
                    lons2 = planet_longitudes(_pd.DatetimeIndex(dates2.values), list(cfg.planets), time_utc=cfg.astro_time_utc)
                    st.write(f"Planet longitudes shape: {lons2.shape}")

                    aspects_map = {0: "conj", 180: "opp", 90: "sq", 60: "tri", 120: "tri"}
                    orb = float(cfg.aspect_orb_deg)
                    ev_rows = []
                    for idx, r in lons2.iterrows():
                        try:
                            row_date = _pd.to_datetime(r["Date"]).normalize()
                            pls = [p for p in r.index if p != "Date"]
                            for i in range(len(pls)):
                                for j in range(i + 1, len(pls)):
                                    a = pls[i]
                                    b = pls[j]
                                    try:
                                        la = float(r[a])
                                        lb = float(r[b])
                                    except (ValueError, TypeError):
                                        continue
                                    d = _angdiff(la, lb)
                                    aspect_result = _best_aspect_closeness(d, orb)
                                    closeness, asp, dist = aspect_result
                                    if asp is not None and closeness > 0:
                                        ev_rows.append({"date": row_date, "planet": f"{a}-{b}", "aspect": aspects_map.get(asp, str(asp)), "weight": float(closeness)})
                        except Exception as inner_err:
                            st.write(f"Error processing row {idx}: {inner_err}")
                            continue

                    astro_events_df = _pd.DataFrame(ev_rows)
                    st.write(f"Astro events created: {len(ev_rows)} events")

                    # Prepare price_df and pivots_df for engine
                    price_df_for_engine = px[["Date", "Close"]].copy().rename(columns={"Date": "date", "Close": "close"})
                    pivots_df_for_engine = _pd.DataFrame()
                    if piv is not None and len(piv) > 0:
                        pivots_df_for_engine = piv.copy()
                        if "Date" in pivots_df_for_engine.columns:
                            pivots_df_for_engine = pivots_df_for_engine.rename(columns={"Date": "date"})
                        if "Type" in pivots_df_for_engine.columns and "pivot_type" not in pivots_df_for_engine.columns:
                            pivots_df_for_engine = pivots_df_for_engine.rename(columns={"Type": "pivot_type"})

                    a_cfg = AstroEngineConfig(
                        pivot_window=int(cfg.turn_tolerance_days) + 1,  # 1 day wider window
                        smear_back=1,    # let effect reach back 1 day
                        smear_fwd=4,     # let effect extend 4 days forward for better signal
                    )
                    astro_res = astro_pivot_confluence_v1(price_df=price_df_for_engine, pivots_df=pivots_df_for_engine, astro_events_df=astro_events_df, config=a_cfg)

                    st.markdown("### Astro output (engine - per pivot/events)")
                    st.markdown("Daily (last 5)")
                    st.dataframe(astro_res.daily.tail(5))
                    st.markdown("Per pivot (last 12)")
                    st.dataframe(astro_res.per_pivot.tail(12))
                    st.markdown("Turn bias (last 20)")
                    st.dataframe(astro_res.turn_bias.tail(20))
                except Exception as e:
                    import traceback
                    st.info(f"Astro engine failed: {e}")
                    st.write(traceback.format_exc())
        
        # Sector summaries
        st.markdown("### Sector leaders (Median Total)")
        if len(df_scores) > 0 and "Sector" in df_scores.columns:
            sec = (df_scores.groupby("Sector")["Total"]
                   .median()
                   .sort_values(ascending=False)
                   .reset_index()
                   .rename(columns={"Total":"MedianTotal"}))
            st.dataframe(sec, use_container_width=True, height=260)

        st.markdown("### Sector outperformance vs QQQ (Median Rel%)")
        bench_label = cfg.benchmark or "QQQ"
        if len(df_scores) > 0 and "Sector" in df_scores.columns and "Rel60_vs_Bench" in df_scores.columns:
            sec2 = (df_scores.groupby("Sector")[["Rel20_vs_Bench","Rel60_vs_Bench","Rel120_vs_Bench"]]
                    .median()
                    .sort_values("Rel60_vs_Bench", ascending=False)
                    .reset_index())
            st.dataframe(sec2, use_container_width=True, height=320)

        # --- Sector Regime table (Analog + RS vs bench) ---
        st.markdown("## Sector Regime (Analog + RS vs Bench)")
        try:
            cfg2 = cfg
            # Only compute if refresh is explicitly True in sidebar
            if run_btn:  # Only run sector scoring when button is pressed
                rows = []
                for sec, etf in cfg2.sector_etfs.items():
                    try:
                        sdf = fetch_price(etf, years=cfg2.years, refresh=refresh)
                        sdf["Date"] = _pd.to_datetime(sdf["Date"]) 
                        ss = run_score(sdf, etf, cfg2)
                        rows.append({
                            "Sector": sec,
                            "ETF": etf,
                            "Total": round(ss.total,2),
                            "MTF": round(ss.mtf,2),
                            "Analog": round(ss.analog,2),
                            "Astro": round(ss.astro,2),
                            "ActiveAnalogYear": ss.active_analog_year,
                            "AnalogQuality": ss.analog_quality,
                            "AnalogTop5": ss.analog_years,
                            "Rel60_vs_Bench": round(ss.rel60*100,2) if ss.rel60==ss.rel60 else None,
                            "CycleDays": ss.cycle_len,
                            "NextTurnWindow": ss.next_turn
                        })
                    except Exception as e:
                        rows.append({"Sector": sec, "ETF": etf, "Error": str(e)})

                sec_df = _pd.DataFrame(rows)
                st.session_state.sector_df = sec_df  # Save to session state
            
            # Display sector df from session state
            if "sector_df" in st.session_state and not st.session_state.sector_df.empty:
                st.dataframe(st.session_state.sector_df, use_container_width=True, height=360)
            else:
                st.info("Run ranking to see sector regime analysis")
        except Exception as e:
            st.info(f"Sector regime unavailable: {e}")

    else:
        st.info("Pick settings on the left and click **Run ranking** to begin.")
