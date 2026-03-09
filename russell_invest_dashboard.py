import streamlit as st
import pandas as pd
import numpy as np
import os


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def load_scores() -> pd.DataFrame:
    """
    Load scores from the most recent ranking.csv
    """
    ranking_path = os.path.join("reports", "ranking.csv")
    if not os.path.exists(ranking_path):
        raise FileNotFoundError(
            f"Ingen ranking.csv funnet i {ranking_path}. "
            "Kjør 'Run ranking' først i hovedappen."
        )
    
    df = pd.read_csv(ranking_path)
    return df


def filter_russell(df: pd.DataFrame) -> pd.DataFrame:
    """
    Filter to Russell 2000 universe if available.
    For now, return all if no Universe column exists.
    """
    if "Universe" in df.columns:
        return df[df["Universe"].str.upper() == "R2000"].copy()
    # If no Universe column, assume all are valid
    return df.copy()


def rating_color(rating: str) -> str:
    rating = str(rating)
    if rating == "Strong Buy":
        return "#0f9d58"  # grønn
    if rating == "Buy":
        return "#34a853"
    if rating == "Hold":
        return "#fbbc05"
    if rating == "Avoid":
        return "#ea4335"
    if rating == "Strong Avoid":
        return "#b31412"
    return "#999999"


# ─────────────────────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────────────────────

def main():
    st.set_page_config(
        page_title="RUSSELL 2000 – Investment Dashboard",
        layout="wide",
    )

    st.title("RUSSELL 2000 – InvestmentScore Top-liste & Short-radar")

    # Load data
    try:
        df_all = load_scores()
    except (FileNotFoundError, NotImplementedError) as e:
        st.error(str(e))
        st.info("💡 Kjør 'Run ranking' i hovedappen (app.py) først for å generere data.")
        st.stop()

    df_all = df_all.copy()
    df_rus = filter_russell(df_all)

    if df_rus.empty:
        st.error("Ingen Russell 2000-tickere funnet i datasettet.")
        st.stop()

    # Sikre numeriske typer
    num_cols = [
        "InvestmentScore", "PhasePos", "DrawdownATH",
        "MTF", "Astro", "Total"
    ]
    for c in num_cols:
        if c in df_rus.columns:
            df_rus[c] = pd.to_numeric(df_rus[c], errors="coerce")

    # ─────────────────────────────────────────────────────────
    # Regime Banner
    # ─────────────────────────────────────────────────────────
    if "Regime" in df_rus.columns and df_rus["Regime"].notna().any():
        regime = df_rus["Regime"].iloc[0]
        regime_score = df_rus.get("RegimeScore", pd.Series([0])).iloc[0] if "RegimeScore" in df_rus.columns else 0.0
        
        if regime == "RiskOn":
            st.success(f"🟢 **Global Regime: {regime}** (score: {regime_score:+.1f}) — Market conditions favor long positions")
        elif regime == "RiskOff":
            st.error(f"🔴 **Global Regime: {regime}** (score: {regime_score:+.1f}) — Market conditions favor defensive positioning")
        else:
            st.info(f"🟡 **Global Regime: {regime}** (score: {regime_score:+.1f}) — Mixed market conditions")

    # ─────────────────────────────────────────────────────────
    # Rating-modus: Absolutt vs Relativ (percentiler)
    # ─────────────────────────────────────────────────────────
    st.markdown("### Rating Mode")
    rating_mode = st.radio(
        "Velg rating-system",
        ["Absolutt (terskler)", "Relativ (percentiler i Russell-universet)"],
        horizontal=True,
        help="Absolutt: Fast terskler (Buy=45+). Relativ: Top 20% = Strong Buy, etc."
    )

    if rating_mode == "Relativ (percentiler i Russell-universet)":
        mask_valid = df_rus["InvestmentScore"].notna()
        scores = df_rus.loc[mask_valid, "InvestmentScore"]

        if not scores.empty:
            pct = scores.rank(pct=True)  # 0–1

            rel_rating = pd.Series(index=scores.index, dtype="object")
            # Percentilgrenser
            rel_rating[pct >= 0.85] = "Strong Buy"
            rel_rating[(pct >= 0.65) & (pct < 0.85)] = "Buy"
            rel_rating[(pct >= 0.35) & (pct < 0.65)] = "Hold"
            rel_rating[(pct >= 0.15) & (pct < 0.35)] = "Avoid"
            rel_rating[pct < 0.15] = "Strong Avoid"

            df_rus.loc[mask_valid, "InvestmentRating"] = rel_rating
            st.caption("📊 Bruker percentil-baserte ratings: Top 15%=Strong Buy, 15-35%=Buy, 35-65%=Hold, 65-85%=Avoid, Bottom 15%=Strong Avoid")

    # ─────────────────────────────────────────────────────────
    # Investment view: fase-filter + short
    # ─────────────────────────────────────────────────────────
    st.markdown("### Investment View")
    view_mode = st.radio(
        "Velg visning",
        [
            "All Tickers",
            "Bottom Phase (Value/Investment)",
            "Mid Phase (Momentum)",
            "ATH Phase (Risk Management)",
            "Short-kandidater (ATH + Lav Kvalitet)",
        ],
        horizontal=True,
    )

    col_filter, col_n = st.columns([3, 1])

    with col_filter:
        min_score = st.slider(
            "Min InvestmentScore (gjelder ikke Short-modus)",
            min_value=0,
            max_value=100,
            value=40,
            step=5,
        )
    with col_n:
        top_n = st.number_input(
            "Antall å vise",
            min_value=5,
            max_value=100,
            value=20,
            step=5,
        )

    # Base-filter: score cut (ikke i short-modus)
    if view_mode == "Short-kandidater (ATH + Lav Kvalitet)":
        df = df_rus.copy()
    else:
        df = df_rus[df_rus["InvestmentScore"] >= min_score].copy()

    # Fase/short-filtrering + sortering
    if view_mode == "Bottom Phase (Value/Investment)":
        df = df[df["PhaseLabel"] == "Bottom"]
        sort_cols = ["InvestmentScore", "Total", "MTF"]
        ascending = [False, False, False]
        st.info(f"🔵 **Bottom Phase**: {len(df)} aksjer på deep discount (12-36 mnd hold)")

    elif view_mode == "Mid Phase (Momentum)":
        df = df[df["PhaseLabel"] == "Mid"]
        sort_cols = ["InvestmentScore", "Total", "MTF"]
        ascending = [False, False, False]
        st.info(f"🟢 **Mid-Range**: {len(df)} momentum-aksjer (3-12 mnd hold)")

    elif view_mode == "ATH Phase (Risk Management)":
        df = df[df["PhaseLabel"] == "ATH"]
        sort_cols = ["DrawdownATH", "InvestmentScore"]
        ascending = [True, False]  # nærmest ATH først
        st.warning(f"🔴 **ATH Zone**: {len(df)} aksjer nær ATH — profit-taking/hedging")

    elif view_mode == "Short-kandidater (ATH + Lav Kvalitet)":
        mask = (
            (df["PhaseLabel"] == "ATH") &
            (df["InvestmentScore"] <= 40) &
            (df["DrawdownATH"] >= -15)
        )
        df = df[mask]
        sort_cols = ["DrawdownATH", "InvestmentScore"]
        ascending = [True, True]   # nærmest ATH, lavest score først
        st.error(f"📉 **Short-kandidater**: {len(df)} aksjer ved ATH med lav kvalitet")
        if len(df) > 0:
            st.caption("Kriterier: ATH fase + InvestmentScore≤40 + DrawdownATH≥-15%")

    else:  # "All Tickers"
        sort_cols = ["InvestmentScore", "Total", "MTF"]
        ascending = [False, False, False]
        st.info(f"📊 **All Tickers**: {len(df)} totalt")

    sort_cols = [c for c in sort_cols if c in df.columns]
    if not sort_cols:
        sort_cols = ["InvestmentScore"]
        ascending = [False]

    df = df.sort_values(sort_cols, ascending=ascending)

    # ─────────────────────────────────────────────────────────
    # Topp-aggregater
    # ─────────────────────────────────────────────────────────
    top_df = df.head(int(top_n))

    col_a, col_b, col_c, col_d = st.columns(4)

    with col_a:
        st.metric("Kandidater i filter", f"{len(df)}")

    with col_b:
        if not top_df.empty and "InvestmentScore" in top_df.columns:
            st.metric(
                "Snitt InvestmentScore",
                f"{top_df['InvestmentScore'].mean():.1f}",
            )

    with col_c:
        if "DrawdownATH" in top_df.columns and not top_df.empty:
            st.metric(
                "Snitt drawdown ATH",
                f"{top_df['DrawdownATH'].mean():.1f} %",
            )

    with col_d:
        if "PhaseLabel" in top_df.columns and not top_df.empty:
            bottom_share = (top_df["PhaseLabel"] == "Bottom").mean() * 100.0
            st.metric(
                "Andel Bottom-fase",
                f"{bottom_share:.1f} %",
            )

    # ─────────────────────────────────────────────────────────
    # Top-liste
    # ─────────────────────────────────────────────────────────
    st.subheader(f"Top {int(top_n)} — {view_mode}")

    if top_df.empty:
        st.info("Ingen tickere i denne visningen.")
        return

    show_cols = [
        "Ticker", "Sector", "Industry",
        "InvestmentScore", "InvestmentRating",
        "PhaseLabel", "PhasePos", "DrawdownATH",
        "Regime", "TFConfluence", "ATR_pct", "Tradeable",
        "OptionProfile", "CycleTriad", "AstroGlobal",
        "MTF", "Astro",
        "ActiveAnalogYear", "AnalogYearLabel",
        "Total", "TurnBias",
        "Ret60", "Rel60_vs_Bench"
    ]
    show_cols = [c for c in show_cols if c in top_df.columns]

    tbl = top_df[show_cols].copy()

    for c in ["InvestmentScore", "PhasePos", "DrawdownATH", "MTF", "Astro", "ATR_pct", "AstroGlobal"]:
        if c in tbl.columns:
            tbl[c] = tbl[c].round(1)

    def style_row(row):
        color = rating_color(row.get("InvestmentRating", ""))
        return [f"background-color: {color}22" for _ in row]

    st.dataframe(
        tbl.style.apply(style_row, axis=1),
        use_container_width=True,
        height=600,
    )

    # ─────────────────────────────────────────────────────────
    # Detaljer for valgt ticker
    # ─────────────────────────────────────────────────────────
    st.subheader("Detaljer — valgt ticker")

    tickers = top_df["Ticker"].tolist()
    if not tickers:
        st.info("Ingen tickere å vise detaljer for.")
        return
        
    sel = st.selectbox("Velg ticker", tickers)

    row = top_df[top_df["Ticker"] == sel].iloc[0]

    c1, c2, c3 = st.columns(3)

    with c1:
        st.metric(
            "InvestmentScore",
            f"{row['InvestmentScore']:.1f}",
            row.get("InvestmentRating", "N/A"),
        )
        if "PhaseLabel" in row and "PhasePos" in row:
            st.metric(
                "Phase",
                f"{row.get('PhaseLabel', 'Unknown')}",
                f"{row.get('PhasePos', 0):.1f} / 100",
            )

    with c2:
        if "DrawdownATH" in row:
            st.metric("Drawdown fra ATH", f"{row['DrawdownATH']:.1f} %")
        if "MTF" in row:
            st.metric("MTF", f"{row['MTF']:.1f}")

    with c3:
        if "Astro" in row:
            st.metric("AstroScore", f"{row['Astro']:.1f}")
        if "ActiveAnalogYear" in row and pd.notna(row['ActiveAnalogYear']):
            st.metric(
                "Analogår",
                f"{int(row['ActiveAnalogYear'])}",
                row.get("AnalogYearLabel", ""),
            )
    
    # Additional enhanced metrics
    if any(k in row for k in ["TFConfluence", "OptionProfile", "Regime", "Tradeable"]):
        st.markdown("**Enhanced Metrics:**")
        c4, c5, c6, c7 = st.columns(4)
        
        with c4:
            if "Regime" in row:
                st.metric("Regime", row.get("Regime", "Unknown"))
        with c5:
            if "TFConfluence" in row:
                st.metric("TF Confluence", row.get("TFConfluence", "Unknown"))
        with c6:
            if "OptionProfile" in row:
                st.metric("Option Profile", row.get("OptionProfile", "NoOptions"))
        with c7:
            if "Tradeable" in row:
                tradeable_status = "✅ Yes" if row.get("Tradeable") else "❌ No"
                st.metric("Tradeable", tradeable_status)
    
    # Sector × Phase Matrix
    if "Sector" in df_rus.columns and "PhaseLabel" in df_rus.columns:
        with st.expander("📊 Sector × Phase Matrix", expanded=False):
            try:
                # Import the function from enhance_scores
                import sys
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                from cycle_app.enhance_scores import build_sector_phase_matrix
                
                matrix = build_sector_phase_matrix(df_rus)
                if not matrix.empty:
                    st.dataframe(matrix, use_container_width=True)
                else:
                    st.caption("No sector/phase data available")
            except Exception as e:
                st.caption(f"Matrix unavailable: {e}")

    st.caption("💡 Tip: Her kan du senere legge inn pris-/analog-/astro-plots for valgt ticker.")


if __name__ == "__main__":
    main()
