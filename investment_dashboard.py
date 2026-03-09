"""
Cycle MVP - Investment & Short Dashboard
Unified dashboard with 4 tabs:
  1. Investment (Bottom/Mid/ATH phase filtering)
  2. SPX/NDX Leaders
  3. Sector Heatmap
  4. Top Shorts
"""
import streamlit as st
import pandas as pd
import numpy as np
import os
try:
    import altair as alt
except ImportError:
    alt = None


# ─────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────

def load_scores(path: str = "reports/ranking.csv") -> pd.DataFrame:
    """Load scores from ranking CSV."""
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"No ranking file found at {path}. "
            "Run 'Run ranking' in main app first."
        )
    return pd.read_csv(path)


@st.cache_data
def load_price_series(
    ticker: str,
    path: str = "data/prices_daily.parquet",
) -> pd.DataFrame:
    """
    Load daily price series for selected ticker.
    Expected format: ['date','Ticker','close'].
    """
    try:
        if not os.path.exists(path):
            return pd.DataFrame()
        df = pd.read_parquet(path)
    except Exception:
        return pd.DataFrame()

    df = df[df["Ticker"].astype(str).str.upper() == ticker.upper()].copy()
    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    return df


@st.cache_data
def load_astro_events(
    ticker: str,
    path: str = "data/astro_events.parquet",
) -> pd.DataFrame:
    """
    Load astro-events for ticker.
    Expected format:
      ['ticker','date','bull_score','bear_score','astro_score','astro_bias']
    """
    try:
        if not os.path.exists(path):
            return pd.DataFrame()
        df = pd.read_parquet(path)
    except Exception:
        return pd.DataFrame()

    df = df[df["ticker"].astype(str).str.upper() == ticker.upper()].copy()
    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    return df


@st.cache_data
def load_pivots(
    ticker: str,
    path: str = "data/pivots.parquet",
) -> pd.DataFrame:
    """
    Load pivot points (H/L) for ticker.
    Expected format: ['ticker','date','type'] where type is 'H' or 'L'
    """
    try:
        if not os.path.exists(path):
            return pd.DataFrame()
        df = pd.read_parquet(path)
    except Exception:
        return pd.DataFrame()

    df = df[df["ticker"].astype(str).str.upper() == ticker.upper()].copy()
    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"])
    return df


def build_price_analog_chart(
    price_df: pd.DataFrame,
    analog_year: int | None,
    pivots_df: pd.DataFrame = None,
    astro_df: pd.DataFrame = None,
    use_spx_analog: bool = False,
) -> alt.Chart | None:
    """
    Build enhanced chart with:
      - current price last 2 years (normalized to 100)
      - analog year overlaid (same ticker or SPX), also normalized
      - pivot markers (H/L points)
      - astro color-coding (bull=green tint, bear=red tint)
    """
    if alt is None or price_df.empty:
        return None

    df = price_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")

    # Take last 2 years of data
    last_date = df["date"].max()
    start_date = last_date - pd.Timedelta(days=730)
    df_recent = df[df["date"] >= start_date].copy()

    if df_recent.empty:
        return None

    # Normalize to 100
    base = df_recent["close"].iloc[0]
    df_recent["norm"] = df_recent["close"] / base * 100.0
    df_recent["serie"] = "Now"

    # Add astro color if available
    if astro_df is not None and not astro_df.empty:
        astro_df = astro_df.copy()
        astro_df["date"] = pd.to_datetime(astro_df["date"])
        # Merge astro bias into price data
        df_recent = df_recent.merge(
            astro_df[["date", "astro_bias"]],
            on="date",
            how="left"
        )
        df_recent["astro_bias"] = df_recent["astro_bias"].fillna("neutral")
    else:
        df_recent["astro_bias"] = "neutral"

    frames = [df_recent[["date", "norm", "serie", "astro_bias"]]]

    # Analog (same ticker or SPX, selected year)
    analog_label = ""
    if analog_year is not None and not np.isnan(analog_year):
        year = int(analog_year)
        
        if use_spx_analog:
            # Load SPX data for analog
            spx_df = load_price_series("SPY")
            if not spx_df.empty:
                df_analog = spx_df[spx_df["date"].dt.year == year].copy()
                analog_label = f"SPX Analog {year}"
            else:
                df_analog = pd.DataFrame()
        else:
            # Use same ticker
            df_analog = df[df["date"].dt.year == year].copy()
            analog_label = f"Analog {year}"
        
        if not df_analog.empty:
            df_analog = df_analog.sort_values("date")
            base_a = df_analog["close"].iloc[0]
            df_analog["norm"] = df_analog["close"] / base_a * 100.0
            # Re-index analog on same x-axis via index-shift
            df_analog = df_analog.reset_index(drop=True)
            df_recent_idx = df_recent.reset_index(drop=True)

            # Align on index, not calendar date
            n = min(len(df_recent_idx), len(df_analog))
            aligned = pd.DataFrame({
                "date": df_recent_idx["date"].iloc[:n].values,
                "norm": df_analog["norm"].iloc[:n].values,
                "astro_bias": "neutral",  # Analog doesn't get astro coloring
            })
            aligned["serie"] = analog_label
            frames.append(aligned)

    plot_df = pd.concat(frames, ignore_index=True)

    # Base line chart with astro color
    base_chart = alt.Chart(plot_df).encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("norm:Q", title="Indexed (start = 100)"),
    )

    # Color by serie for analog, and by astro_bias for "Now"
    color_condition = alt.condition(
        alt.datum.serie == "Now",
        alt.Color(
            "astro_bias:N",
            scale=alt.Scale(
                domain=["bull", "neutral", "bear"],
                range=["#34a853", "#4285f4", "#ea4335"]
            ),
            legend=None
        ),
        alt.value("#ff9800")  # Orange for analog
    )

    line = base_chart.mark_line(size=2).encode(
        color=color_condition,
        strokeDash=alt.condition(
            alt.datum.serie == "Now",
            alt.value([0]),  # Solid line
            alt.value([5, 5])  # Dashed for analog
        )
    )

    charts = [line]

    # Add pivot markers if available
    if pivots_df is not None and not pivots_df.empty:
        pivots_df = pivots_df.copy()
        pivots_df["date"] = pd.to_datetime(pivots_df["date"])
        pivots_df = pivots_df[pivots_df["date"] >= start_date]
        
        if not pivots_df.empty:
            # Merge with price to get norm values
            pivots_with_price = pivots_df.merge(
                df_recent[["date", "norm"]],
                on="date",
                how="left"
            )
            
            if not pivots_with_price.empty:
                pivot_chart = alt.Chart(pivots_with_price).mark_point(
                    size=100,
                    filled=True
                ).encode(
                    x="date:T",
                    y="norm:Q",
                    shape=alt.Shape(
                        "type:N",
                        scale=alt.Scale(
                            domain=["H", "L"],
                            range=["triangle-down", "triangle-up"]
                        ),
                        legend=alt.Legend(title="Pivots")
                    ),
                    color=alt.Color(
                        "type:N",
                        scale=alt.Scale(
                            domain=["H", "L"],
                            range=["#ea4335", "#34a853"]
                        ),
                        legend=None
                    )
                )
                charts.append(pivot_chart)

    combined = alt.layer(*charts).properties(
        height=280,
        title="Price + Analog Year (with Pivots & Astro Color)"
    )
    
    return combined


def build_price_analog_forecast_chart(
    price_df: pd.DataFrame,
    analog_year: int | None,
    next_turn_window: str | None,
    forecast_days: int,
    pivots_df: pd.DataFrame = None,
    astro_df: pd.DataFrame = None,
    use_spx_analog: bool = False,
) -> alt.Chart | None:
    """
    Build FORECAST chart with:
      - current price last 2 years (normalized to 100)
      - analog year overlaid with forecast continuation (stiplet)
      - vertical "today" line
      - NextTurnWindow shaded band
      - pivot markers and astro color-coding
    """
    if alt is None or price_df.empty:
        return None

    df = price_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")

    # Historical window (last 2 years)
    last_date = df["date"].max()
    start_date = last_date - pd.Timedelta(days=730)
    df_recent = df[df["date"] >= start_date].copy()
    df_recent = df_recent.reset_index(drop=True)

    if df_recent.empty:
        return None

    # Normalize to 100
    base_now = df_recent["close"].iloc[0]
    df_recent["now_norm"] = df_recent["close"] / base_now * 100.0
    df_recent["serie"] = "Now"

    # Timeline for forecast (define early so it can be used in astro extension)
    future_dates = pd.date_range(
        last_date + pd.Timedelta(days=1),
        last_date + pd.Timedelta(days=forecast_days),
        freq="D",
    )
    timeline = pd.concat(
        [df_recent["date"], pd.Series(future_dates, name="date")],
        ignore_index=True,
    )

    # Add astro color if available
    if astro_df is not None and not astro_df.empty:
        astro_df = astro_df.copy()
        astro_df["date"] = pd.to_datetime(astro_df["date"])
        
        # Extend astro into future by repeating pattern
        if len(astro_df) > 0:
            # Get last 365 days of astro pattern for cycling
            astro_pattern = astro_df.tail(365).copy()
            
            # Create future astro by repeating pattern
            future_astro = []
            for future_date in future_dates:
                # Find similar day in pattern (modulo 365)
                days_ahead = (future_date - last_date).days
                pattern_idx = days_ahead % len(astro_pattern)
                bias = astro_pattern["astro_bias"].iloc[pattern_idx]
                future_astro.append({"date": future_date, "astro_bias": bias})
            
            if future_astro:
                future_astro_df = pd.DataFrame(future_astro)
                astro_df = pd.concat([astro_df, future_astro_df], ignore_index=True)
        
        df_recent = df_recent.merge(
            astro_df[["date", "astro_bias"]],
            on="date",
            how="left"
        )
        df_recent["astro_bias"] = df_recent["astro_bias"].fillna("neutral")
    else:
        df_recent["astro_bias"] = "neutral"

    frames = []

    # Now price (historical + forecast continuation)
    # Historical part
    frames.append(
        pd.DataFrame(
            {
                "date": df_recent["date"],
                "value": df_recent["now_norm"],
                "serie": "Now",
                "segment": "Past",
                "astro_bias": df_recent["astro_bias"],
            }
        )
    )
    
    # Future part - extend "Now" line into forecast using trend or flat
    if len(df_recent) >= 20:
        # Simple linear trend continuation
        recent_prices = df_recent["now_norm"].tail(20).values
        recent_dates_num = np.arange(len(recent_prices))
        
        # Fit simple linear trend
        coeffs = np.polyfit(recent_dates_num, recent_prices, 1)
        slope = coeffs[0]
        
        # Project forward
        last_val = df_recent["now_norm"].iloc[-1]
        forecast_now = []
        
        for i, future_date in enumerate(future_dates, start=1):
            projected_val = last_val + slope * i
            
            # Get astro bias for this future date
            future_astro_bias = "neutral"
            if astro_df is not None and not astro_df.empty:
                astro_match = astro_df[astro_df["date"] == future_date]
                if not astro_match.empty:
                    future_astro_bias = astro_match["astro_bias"].iloc[0]
            
            forecast_now.append({
                "date": future_date,
                "value": projected_val,
                "serie": "Now",
                "segment": "Forecast",
                "astro_bias": future_astro_bias,
            })
        
        if forecast_now:
            frames.append(pd.DataFrame(forecast_now))

    # Analog with forecast
    if analog_year is not None and not np.isnan(analog_year):
        year = int(analog_year)
        
        if use_spx_analog:
            # Load SPX data for analog
            spx_df = load_price_series("SPY")
            if not spx_df.empty:
                df_analog = spx_df[spx_df["date"].dt.year == year].copy()
                analog_label = f"SPX Analog {year}"
            else:
                df_analog = pd.DataFrame()
        else:
            # Use same ticker
            df_analog = df[df["date"].dt.year == year].copy()
            analog_label = f"Analog {year}"
        
        if not df_analog.empty:
            df_analog = df_analog.sort_values("date").reset_index(drop=True)
            base_a = df_analog["close"].iloc[0]
            df_analog["norm"] = df_analog["close"] / base_a * 100.0

            # Find best matching period in analog year using correlation
            # Use last N days of current price to find best match
            lookback = min(60, len(df_recent))
            current_pattern = df_recent["now_norm"].tail(lookback).values
            
            # Normalize current pattern for correlation
            current_norm = (current_pattern - current_pattern.mean()) / (current_pattern.std() + 1e-8)
            
            # Search for best match in analog year
            best_corr = -999
            best_idx = 0
            
            for start_idx in range(len(df_analog) - lookback):
                analog_pattern = df_analog["norm"].iloc[start_idx:start_idx+lookback].values
                if len(analog_pattern) == lookback:
                    analog_norm = (analog_pattern - analog_pattern.mean()) / (analog_pattern.std() + 1e-8)
                    corr = np.corrcoef(current_norm, analog_norm)[0, 1]
                    if corr > best_corr:
                        best_corr = corr
                        best_idx = start_idx + lookback  # Start forecast from end of match
            
            # Build complete analog timeline (historical + forecast)
            # Start from beginning of timeline and align with analog data
            analog_extended = []
            
            # Calculate offset: how far back from last_date to start showing analog
            days_back = len(df_recent["date"]) - 1  # Timeline starts days_back before last_date
            
            for i in range(len(timeline)):
                target_date = timeline.iloc[i]
                
                # Calculate position relative to "now" (last_date)
                days_from_now = (target_date - last_date).days
                
                # Map to analog index
                analog_idx = best_idx + days_from_now
                
                # Use available data or extend if needed
                if 0 <= analog_idx < len(df_analog):
                    val = df_analog["norm"].iloc[analog_idx]
                elif analog_idx >= len(df_analog):
                    # Extend using last trend
                    last_vals = df_analog["norm"].tail(10).values
                    trend = (last_vals[-1] - last_vals[0]) / len(last_vals)
                    days_beyond = analog_idx - len(df_analog)
                    val = df_analog["norm"].iloc[-1] + trend * days_beyond
                else:
                    continue  # Skip if before analog data starts
                
                segment = "Forecast" if target_date > last_date else "Past"
                
                analog_extended.append({
                    "date": target_date,
                    "value": val,
                    "segment": segment,
                })
            
            if analog_extended:
                analog_all = pd.DataFrame(analog_extended)
                analog_all["serie"] = analog_label
                analog_all["astro_bias"] = "neutral"
                frames.append(analog_all)
    else:
        # No analog year - create simple trend-based forecast
        if len(df_recent) >= 60:
            # Use last 60 days to calculate trend
            recent_60 = df_recent.tail(60)
            daily_return = (recent_60["close"].iloc[-1] / recent_60["close"].iloc[0]) ** (1/60) - 1
            
            # Project forward
            last_val = df_recent["now_norm"].iloc[-1]
            forecast_vals = []
            for i in range(1, forecast_days + 1):
                forecast_vals.append(last_val * ((1 + daily_return) ** i))
            
            forecast_df = pd.DataFrame({
                "date": future_dates[:len(forecast_vals)],
                "value": forecast_vals,
                "segment": "Forecast",
                "serie": "Trend Forecast",
                "astro_bias": "neutral"
            })
            frames.append(forecast_df)

    plot_df = pd.concat(frames, ignore_index=True)

    # Split into Now and Analog series for better rendering
    now_df = plot_df[plot_df["serie"] == "Now"].copy()
    analog_df = plot_df[plot_df["serie"] != "Now"].copy()

    # Base chart
    base = alt.Chart(now_df).encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("value:Q", title="Indexed (start = 100)"),
    )

    # Now line - single continuous line with varying colors based on astro
    # Create color mapping for astro bias
    now_line = base.mark_line(size=2.5, interpolate="monotone").encode(
        color=alt.Color(
            "astro_bias:N",
            scale=alt.Scale(
                domain=["bull", "neutral", "bear"],
                range=["#34a853", "#4285f4", "#ea4335"]
            ),
            legend=None
        ),
        strokeDash=alt.condition(
            alt.datum.segment == "Forecast",
            alt.value([5, 5]),
            alt.value([])
        ),
        opacity=alt.condition(
            alt.datum.segment == "Forecast",
            alt.value(0.8),
            alt.value(1.0)
        )
    )

    layers = [now_line]

    # Analog line(s) if available
    if not analog_df.empty:
        analog_base = alt.Chart(analog_df).encode(
            x=alt.X("date:T"),
            y=alt.Y("value:Q"),
        )
        
        analog_line = analog_base.mark_line(size=2, color="#ff9800", interpolate="monotone").encode(
            strokeDash=alt.condition(
                alt.datum.segment == "Forecast",
                alt.value([4, 4]),
                alt.value([])
            ),
            opacity=alt.condition(
                alt.datum.segment == "Forecast",
                alt.value(0.7),
                alt.value(1.0)
            )
        )
        layers.append(analog_line)

    # Vertical "today" line
    today_rule = alt.Chart(
        pd.DataFrame({"date": [last_date]})
    ).mark_rule(color="gray", strokeDash=[2, 2], strokeWidth=1.5).encode(x="date:T")
    layers.append(today_rule)

    # NextTurnWindow shading
    if next_turn_window:
        try:
            parts = str(next_turn_window).split("..")
            if len(parts) == 2:
                w_start = pd.to_datetime(parts[0])
                w_end = pd.to_datetime(parts[1])
                band_df = pd.DataFrame({"start": [w_start], "end": [w_end]})
                band = (
                    alt.Chart(band_df)
                    .mark_rect(opacity=0.15, color="purple")
                    .encode(
                        x="start:T",
                        x2="end:T",
                    )
                )
                layers.append(band)
        except Exception:
            pass  # ignore format errors

    # Add pivot markers if available
    if pivots_df is not None and not pivots_df.empty:
        pivots_df = pivots_df.copy()
        pivots_df["date"] = pd.to_datetime(pivots_df["date"])
        pivots_df = pivots_df[pivots_df["date"] >= start_date]
        
        if not pivots_df.empty:
            # Merge with price to get norm values
            pivots_with_price = pivots_df.merge(
                df_recent[["date", "now_norm"]],
                on="date",
                how="left"
            )
            pivots_with_price = pivots_with_price.rename(columns={"now_norm": "value"})
            
            if not pivots_with_price.empty:
                pivot_chart = alt.Chart(pivots_with_price).mark_point(
                    size=100,
                    filled=True
                ).encode(
                    x="date:T",
                    y="value:Q",
                    shape=alt.Shape(
                        "type:N",
                        scale=alt.Scale(
                            domain=["H", "L"],
                            range=["triangle-down", "triangle-up"]
                        ),
                        legend=alt.Legend(title="Pivots")
                    ),
                    color=alt.Color(
                        "type:N",
                        scale=alt.Scale(
                            domain=["H", "L"],
                            range=["#ea4335", "#34a853"]
                        ),
                        legend=None
                    )
                )
                layers.append(pivot_chart)

    combined = alt.layer(*layers).properties(
        height=300,
        title="Price + Analog Forecast (Pivots & Astro Color)"
    )
    
    return combined


def calculate_astro_pivot_correlation(astro_df: pd.DataFrame, pivots_df: pd.DataFrame, price_df: pd.DataFrame) -> dict:
    """
    Analyze which astro events historically preceded High vs Low pivots for THIS specific ticker.
    Returns scoring weights calibrated to this stock's behavior.
    """
    if astro_df.empty or pivots_df.empty:
        return {"bull_events": {}, "bear_events": {}, "confidence": 0}
    
    astro_df = astro_df.copy()
    pivots_df = pivots_df.copy()
    
    astro_df["date"] = pd.to_datetime(astro_df["date"])
    if "Date" in pivots_df.columns:
        pivots_df["date"] = pd.to_datetime(pivots_df["Date"])
    else:
        pivots_df["date"] = pd.to_datetime(pivots_df["date"])
    
    # Analyze astro events near pivots (within 5 days)
    window = 5
    bull_events = []  # Events near Low pivots (bullish turns)
    bear_events = []  # Events near High pivots (bearish turns)
    
    for _, pivot in pivots_df.iterrows():
        pivot_date = pivot["date"]
        pivot_type = pivot.get("Type") or pivot.get("pivot_type") or pivot.get("type")
        
        # Find astro events within window
        nearby_astro = astro_df[
            (astro_df["date"] >= pivot_date - pd.Timedelta(days=window)) &
            (astro_df["date"] <= pivot_date + pd.Timedelta(days=window))
        ]
        
        for _, astro_row in nearby_astro.iterrows():
            bull_score = astro_row.get("bull_score", 0)
            bear_score = astro_row.get("bear_score", 0)
            
            if pivot_type == "High":
                # High pivot = bearish turn, so current bull events were FALSE signals
                if bull_score > 20:
                    bear_events.append({"strength": bull_score, "type": "false_bull"})
                if bear_score > 20:
                    bear_events.append({"strength": bear_score, "type": "true_bear"})
            
            elif pivot_type == "Low":
                # Low pivot = bullish turn, so current bear events were FALSE signals
                if bear_score > 20:
                    bull_events.append({"strength": bear_score, "type": "false_bear"})
                if bull_score > 20:
                    bull_events.append({"strength": bull_score, "type": "true_bull"})
    
    # Calculate confidence and typical strengths
    total_samples = len(bull_events) + len(bear_events)
    confidence = min(total_samples / 20.0, 1.0)  # Need ~20 samples for good confidence
    
    return {
        "bull_events": bull_events,
        "bear_events": bear_events,
        "confidence": confidence,
        "bull_count": len(bull_events),
        "bear_count": len(bear_events)
    }


def build_astro_forecast_chart(
    astro_df: pd.DataFrame,
    forecast_days: int,
    last_price_date: pd.Timestamp,
    pivots_df: pd.DataFrame = None,
    price_df: pd.DataFrame = None,
) -> alt.Chart | None:
    """
    Display bull/bear astro with CALIBRATED forecast based on this ticker's historical pivot behavior.
    Shows historical astro + future calculated events weighted by what worked for THIS stock.
    """
    if alt is None or astro_df.empty:
        return None

    df = astro_df.copy()
    df["date"] = pd.to_datetime(df["date"])

    # Calibrate astro scoring based on pivot history
    calibration = {"confidence": 0}
    if pivots_df is not None and not pivots_df.empty and price_df is not None:
        calibration = calculate_astro_pivot_correlation(astro_df, pivots_df, price_df)
    
    confidence = calibration.get("confidence", 0)

    # Historical window
    start_date = last_price_date - pd.Timedelta(days=730)
    df_hist = df[(df["date"] >= start_date) & (df["date"] <= last_price_date)].copy()

    # Calculate REAL future astro events with calibrated scoring
    try:
        from cycle_app.astro import planet_longitudes, _angdiff, _best_aspect_closeness
        
        future_dates_range = pd.date_range(
            last_price_date + pd.Timedelta(days=1),
            last_price_date + pd.Timedelta(days=forecast_days),
            freq="D"
        )
        
        # Calculate planet positions for future dates
        planets = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
        future_lons = planet_longitudes(pd.DatetimeIndex(future_dates_range), planets, time_utc="12:00")
        
        # Build future astro events from planetary aspects
        future_rows = []
        orb = 3.0  # aspect orb in degrees
        
        # Calibration factors (if we have enough history)
        bull_weight = 1.0
        bear_weight = 1.0
        
        if confidence > 0.5:
            # Adjust weights based on what actually worked for this stock
            bull_count = calibration.get("bull_count", 0)
            bear_count = calibration.get("bear_count", 0)
            
            if bull_count > bear_count * 1.5:
                bull_weight = 1.3
                bear_weight = 0.8
            elif bear_count > bull_count * 1.5:
                bull_weight = 0.8
                bear_weight = 1.3
        
        for _, row in future_lons.iterrows():
            date = pd.to_datetime(row["Date"]).normalize()
            bull_score = 0.0
            bear_score = 0.0
            
            # Check all planet pairs for aspects
            for i, p1 in enumerate(planets):
                for p2 in planets[i+1:]:
                    try:
                        lon1 = float(row[p1])
                        lon2 = float(row[p2])
                        diff = _angdiff(lon1, lon2)
                        
                        # Check for major aspects
                        closeness, aspect, dist = _best_aspect_closeness(diff, orb)
                        
                        if closeness > 0 and aspect is not None:
                            weight = closeness
                            
                            # Apply calibrated weights
                            if aspect in [60, 120]:  # Trines, Sextiles
                                bull_score += weight * 10 * bull_weight
                            elif aspect in [90, 180]:  # Squares, Oppositions
                                bear_score += weight * 10 * bear_weight
                            elif aspect == 0:  # Conjunctions
                                if p1 in ["Saturn", "Pluto"] or p2 in ["Saturn", "Pluto"]:
                                    bear_score += weight * 8 * bear_weight
                                else:
                                    bull_score += weight * 5 * bull_weight
                    except:
                        continue
            
            future_rows.append({
                "date": date,
                "bull_score": min(bull_score, 100),
                "bear_score": min(bear_score, 100),
                "segment": "Forecast"
            })
        
        df_future = pd.DataFrame(future_rows)
        df_hist["segment"] = "Past"
        df = pd.concat([df_hist, df_future], ignore_index=True)
        
    except Exception as e:
        # Fallback
        print(f"Astro calculation failed: {e}, using pattern fallback")
        pattern = df.tail(365).copy().sort_values("date")
        future_dates = pd.date_range(
            last_price_date + pd.Timedelta(days=1),
            last_price_date + pd.Timedelta(days=forecast_days),
            freq="D"
        )
        future_rows = []
        for future_date in future_dates:
            days_ahead = (future_date - last_price_date).days
            pattern_idx = days_ahead % len(pattern)
            pattern_row = pattern.iloc[pattern_idx]
            future_rows.append({
                "date": future_date,
                "bull_score": pattern_row["bull_score"],
                "bear_score": pattern_row["bear_score"],
                "segment": "Forecast"
            })
        df_future = pd.DataFrame(future_rows)
        df_hist["segment"] = "Past"
        df = pd.concat([df_hist, df_future], ignore_index=True)

    if df.empty:
        return None

    df["bull"] = df["bull_score"]
    df["bear"] = -df["bear_score"]

    plot_df = pd.melt(
        df,
        id_vars=["date", "segment"],
        value_vars=["bull", "bear"],
        var_name="type",
        value_name="score",
    )

    base = alt.Chart(plot_df).encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("score:Q", title="Astro score"),
        color=alt.Color(
            "type:N",
            scale=alt.Scale(
                domain=["bull", "bear"],
                range=["#34a853", "#ea4335"],
            ),
            legend=alt.Legend(title=""),
        ),
        opacity=alt.condition(
            alt.datum.segment == "Forecast",
            alt.value(0.6),
            alt.value(1.0),
        ),
    )

    bars = base.mark_bar()

    today_rule = alt.Chart(
        pd.DataFrame({"date": [last_price_date]})
    ).mark_rule(color="gray", strokeDash=[2, 2], strokeWidth=1.5).encode(x="date:T")
    
    # Add confidence indicator
    title_suffix = f" (Calibrated, conf: {confidence:.0%})" if confidence > 0.3 else " (Generic weights)"

    return alt.layer(bars, today_rule).properties(
        height=220,
        title=f"Astro Bull/Bear Events + Forecast{title_suffix}"
    )


def build_astro_chart(astro_df: pd.DataFrame) -> alt.Chart | None:
    """
    Display bull/bear astro last 2 years as bar chart (LEGACY - kept for compatibility).
    """
    if alt is None or astro_df.empty:
        return None

    df = astro_df.copy()
    df["date"] = pd.to_datetime(df["date"])

    last_date = df["date"].max()
    start_date = last_date - pd.Timedelta(days=730)
    df = df[df["date"] >= start_date].copy()

    if df.empty:
        return None

    # bull_score positive, bear_score negative for visual direction
    df["bull"] = df["bull_score"]
    df["bear"] = -df["bear_score"]

    plot_df = pd.melt(
        df,
        id_vars=["date"],
        value_vars=["bull", "bear"],
        var_name="type",
        value_name="score",
    )

    base_chart = alt.Chart(plot_df).encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("score:Q", title="Astro score"),
        color=alt.Color(
            "type:N",
            scale=alt.Scale(
                domain=["bull", "bear"],
                range=["#34a853", "#ea4335"],
            ),
            legend=alt.Legend(title=""),
        ),
    )

    bars = base_chart.mark_bar(opacity=0.7)
    return bars.properties(height=200, title="Astro Bull/Bear Events")


def rating_color(rating: str) -> str:
    """Return color hex for investment rating."""
    rating = str(rating)
    if rating == "Strong Buy":
        return "#0f9d58"
    if rating == "Buy":
        return "#34a853"
    if rating == "Hold":
        return "#fbbc05"
    if rating == "Avoid":
        return "#ea4335"
    if rating == "Strong Avoid":
        return "#b31412"
    return "#999999"


def build_sector_phase_matrix(scores_df: pd.DataFrame) -> pd.DataFrame:
    """Build sector × phase aggregation matrix."""
    df = scores_df.copy()
    if "Sector" not in df.columns or "PhaseLabel" not in df.columns:
        return pd.DataFrame()
    
    mat = (
        df.groupby(["Sector", "PhaseLabel"])
        .agg(
            n=("Ticker", "count"),
            mean_score=("InvestmentScore", "mean"),
        )
        .reset_index()
    )
    
    # Pivot for better display
    pivot = mat.pivot(index="Sector", columns="PhaseLabel", values="n").fillna(0)
    
    # Add mean scores as well
    pivot_scores = mat.pivot(index="Sector", columns="PhaseLabel", values="mean_score")
    
    # Combine: count (score)
    result = pivot.copy()
    for phase in ["Bottom", "Mid", "ATH"]:
        if phase in result.columns and phase in pivot_scores.columns:
            result[f"{phase}_Score"] = pivot_scores[phase].round(1)
    
    # Reorder columns
    col_order = []
    for phase in ["Bottom", "Mid", "ATH"]:
        if phase in result.columns:
            col_order.append(phase)
            if f"{phase}_Score" in result.columns:
                col_order.append(f"{phase}_Score")
    
    result = result[[c for c in col_order if c in result.columns]]
    result["Total"] = pivot.sum(axis=1)
    
    return result.sort_values("Total", ascending=False).reset_index()


# ─────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────

def main():
    st.set_page_config(
        page_title="Cycle MVP – Investment & Short Dashboard",
        layout="wide",
    )

    st.title("🎯 Cycle MVP – Investment & Short Dashboard")

    # Load data
    try:
        df_all = load_scores()
    except FileNotFoundError as e:
        st.error(str(e))
        st.info("💡 Run 'Run ranking' in main app (app.py) first to generate ranking.csv")
        st.stop()

    df_all = df_all.copy()

    # Ensure UniverseGroup exists (fallback if not tagged)
    if "UniverseGroup" not in df_all.columns:
        df_all["UniverseGroup"] = "OTHER"
        st.caption("⚠️ Universe tagging not available - run ranking again to get SPX/NDX/RUT tags")

    # Ensure numeric columns
    num_cols = [
        "InvestmentScore", "PhasePos", "DrawdownATH",
        "MTF", "Astro", "Total", "AstroScore", "AstroGlobal", "ATR_pct"
    ]
    for c in num_cols:
        if c in df_all.columns:
            df_all[c] = pd.to_numeric(df_all[c], errors="coerce")

    # Regime banner
    if "Regime" in df_all.columns and df_all["Regime"].notna().any():
        reg = df_all["Regime"].iloc[0]
        rscore = df_all.get("RegimeScore", pd.Series([0])).iloc[0] if "RegimeScore" in df_all.columns else 0.0
        
        if reg == "RiskOn":
            st.success(f"🟢 **Global Regime: {reg}** (score: {rscore:+.1f}) — Market conditions favor long positions")
        elif reg == "RiskOff":
            st.error(f"🔴 **Global Regime: {reg}** (score: {rscore:+.1f}) — Market conditions favor defensive positioning")
        else:
            st.info(f"🟡 **Global Regime: {reg}** (score: {rscore:+.1f}) — Mixed market conditions")

    # Universe selector
    st.markdown("### Universe Selection")
    uni = st.radio(
        "Select universe",
        ["Russell/SmallCap", "SPX+NDX", "All"],
        horizontal=True,
    )

    if uni == "Russell/SmallCap":
        df = df_all[df_all["UniverseGroup"].isin(["RUT", "OTHER"])].copy()
    elif uni == "SPX+NDX":
        df = df_all[df_all["UniverseGroup"].isin(["SPX", "NDX"])].copy()
    else:
        df = df_all.copy()

    st.caption(f"📊 {len(df)} tickers in selected universe")

    # Rating mode
    st.markdown("### Rating Mode")
    rating_mode = st.radio(
        "Select rating system",
        ["Absolutt (terskler)", "Relativ (percentiler i valgt univers)"],
        horizontal=True,
        help="Absolutt: Fixed thresholds (Buy=45+). Relativ: Top 15% = Strong Buy, etc."
    )

    if rating_mode == "Relativ (percentiler i valgt univers)":
        mask_valid = df["InvestmentScore"].notna()
        scores = df.loc[mask_valid, "InvestmentScore"]
        if not scores.empty:
            pct = scores.rank(pct=True)

            rel_rating = pd.Series(index=scores.index, dtype="object")
            rel_rating[pct >= 0.85] = "Strong Buy"
            rel_rating[(pct >= 0.65) & (pct < 0.85)] = "Buy"
            rel_rating[(pct >= 0.35) & (pct < 0.65)] = "Hold"
            rel_rating[(pct >= 0.15) & (pct < 0.35)] = "Avoid"
            rel_rating[pct < 0.15] = "Strong Avoid"

            df.loc[mask_valid, "InvestmentRating"] = rel_rating
            st.caption("📊 Using percentile ratings: Top 15%=Strong Buy, 15-35%=Buy, 35-65%=Hold, 65-85%=Avoid, Bottom 15%=Strong Avoid")

    # Tabs: 1) Invest 2) SPX/NDX Leaders 3) Sector Heatmap 4) Top Shorts
    tab_inv, tab_leaders, tab_heatmap, tab_shorts = st.tabs(
        [
            "📈 Investment (Bottom/Mid/ATH)",
            "🏆 SPX/NDX Leaders",
            "🗺️ Sector Heatmap",
            "📉 Top Shorts",
        ]
    )

    # ─────────────────────────────────────────────────────────
    # TAB 1 – Investment
    # ─────────────────────────────────────────────────────────
    with tab_inv:
        st.subheader("Investment View")

        view_mode = st.radio(
            "Filter by investment phase",
            [
                "All Tickers",
                "Bottom Phase (Value/Investment)",
                "Mid Phase (Momentum)",
                "ATH Phase (Risk Management)",
                "Short-kandidater (ATH + Lav Kvalitet)",
            ],
            horizontal=True,
            key="inv_view_mode"
        )

        col_filter, col_n = st.columns([3, 1])

        with col_filter:
            min_score = st.slider(
                "Min InvestmentScore (not applied to Short mode)",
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

        if view_mode == "Short-kandidater (ATH + Lav Kvalitet)":
            df_view = df.copy()
        else:
            df_view = df[df["InvestmentScore"] >= min_score].copy()

        if view_mode == "Bottom Phase (Value/Investment)":
            df_view = df_view[df_view["PhaseLabel"] == "Bottom"]
            sort_cols = ["InvestmentScore", "Total", "MTF"]
            ascending = [False, False, False]
            st.info(f"🔵 **Bottom Phase**: {len(df_view)} aksjer på deep discount (12-36 mnd hold)")

        elif view_mode == "Mid Phase (Momentum)":
            df_view = df_view[df_view["PhaseLabel"] == "Mid"]
            sort_cols = ["InvestmentScore", "Total", "MTF"]
            ascending = [False, False, False]
            st.info(f"🟢 **Mid-Range**: {len(df_view)} momentum-aksjer (3-12 mnd hold)")

        elif view_mode == "ATH Phase (Risk Management)":
            df_view = df_view[df_view["PhaseLabel"] == "ATH"]
            sort_cols = ["DrawdownATH", "InvestmentScore"]
            ascending = [True, False]
            st.warning(f"🔴 **ATH Zone**: {len(df_view)} aksjer nær ATH — profit-taking/hedging")

        elif view_mode == "Short-kandidater (ATH + Lav Kvalitet)":
            mask = (
                (df_view["PhaseLabel"] == "ATH")
                & (df_view["InvestmentScore"] <= 40)
                & (df_view.get("Tradeable", True))
                & (df_view["DrawdownATH"] >= -15)
            )
            df_view = df_view[mask]
            sort_cols = ["DrawdownATH", "InvestmentScore"]
            ascending = [True, True]
            st.error(f"📉 **Short-kandidater**: {len(df_view)} aksjer ved ATH med lav kvalitet")
            if len(df_view) > 0:
                st.caption("Kriterier: ATH fase + InvestmentScore≤40 + Tradeable + DrawdownATH≥-15%")

        else:  # All Tickers
            sort_cols = ["InvestmentScore", "Total", "MTF"]
            ascending = [False, False, False]
            st.info(f"📊 **All Tickers**: {len(df_view)} totalt")

        sort_cols = [c for c in sort_cols if c in df_view.columns]
        if not sort_cols:
            sort_cols = ["InvestmentScore"]
            ascending = [False]

        df_view = df_view.sort_values(sort_cols, ascending=ascending)
        top_df = df_view.head(int(top_n))

        # Metrics
        col_a, col_b, col_c, col_d = st.columns(4)

        with col_a:
            st.metric("Kandidater i filter", f"{len(df_view)}")
        with col_b:
            if not top_df.empty and "InvestmentScore" in top_df.columns:
                st.metric(
                    "Snitt InvestmentScore (Top)",
                    f"{top_df['InvestmentScore'].mean():.1f}",
                )
        with col_c:
            if "DrawdownATH" in top_df.columns and not top_df.empty:
                st.metric(
                    "Snitt drawdown ATH (Top)",
                    f"{top_df['DrawdownATH'].mean():.1f} %",
                )
        with col_d:
            if "PhaseLabel" in top_df.columns and not top_df.empty:
                bottom_share = (top_df["PhaseLabel"] == "Bottom").mean() * 100.0
                st.metric(
                    "Andel Bottom-fase",
                    f"{bottom_share:.1f} %",
                )

        st.markdown(f"### Top {int(top_n)} — {view_mode}")

        if top_df.empty:
            st.info("Ingen tickere i denne visningen.")
        else:
            show_cols = [
                "Ticker", "Sector",
                "InvestmentScore", "InvestmentRating",
                "PhaseLabel", "PhasePos", "DrawdownATH",
                "MTF", "AstroScore", "AstroGlobal",
                "AnalogYearLabel",
                "UniverseGroup",
                "Regime",
                "TFConfluence",
                "ATR_pct", "Tradeable",
                "OptionProfile",
                "CycleTriad",
                "Total", "TurnBias",
            ]
            show_cols = [c for c in show_cols if c in top_df.columns]
            tbl = top_df[show_cols].copy()

            for c in ["InvestmentScore", "PhasePos", "DrawdownATH", "MTF", "AstroScore", "AstroGlobal", "ATR_pct"]:
                if c in tbl.columns:
                    tbl[c] = tbl[c].round(1)

            def style_row(row):
                color = rating_color(row.get("InvestmentRating", ""))
                return [f"background-color: {color}22" for _ in row]

            st.dataframe(
                tbl.style.apply(style_row, axis=1),
                use_container_width=True,
                height=550,
            )

            # Ticker details
            st.subheader("Detaljer — valgt ticker")
            tickers = top_df["Ticker"].tolist()
            if tickers:
                sel = st.selectbox("Velg ticker", tickers, key="inv_ticker_sel")
                row = top_df[top_df["Ticker"] == sel].iloc[0]

                c1, c2, c3, c4 = st.columns(4)

                with c1:
                    st.metric(
                        "InvestmentScore",
                        f"{row.get('InvestmentScore', 0):.1f}",
                        row.get("InvestmentRating", "N/A"),
                    )
                    st.metric(
                        "Phase",
                        str(row.get("PhaseLabel", "Unknown")),
                        f"{row.get('PhasePos', 0):.1f} / 100",
                    )
                with c2:
                    st.metric("Drawdown ATH", f"{row.get('DrawdownATH', 0):.1f} %")
                    st.metric("MTF", f"{row.get('MTF', 0):.1f}")
                with c3:
                    if "AstroScore" in row and pd.notna(row["AstroScore"]):
                        st.metric("AstroScore", f"{row['AstroScore']:.1f}")
                    if "AstroGlobal" in row and pd.notna(row["AstroGlobal"]):
                        st.metric("AstroGlobal", f"{row['AstroGlobal']:.2f}")
                with c4:
                    if "OptionProfile" in row:
                        st.metric("Option Profile", row.get("OptionProfile", "NoOptions"))
                    if "Tradeable" in row:
                        tradeable_status = "✅ Yes" if row.get("Tradeable") else "❌ No"
                        st.metric("Tradeable", tradeable_status)

                # Pris + analog + astro-plots
                st.markdown("### 📊 Charts – Price / Analog / Astro + FORECAST")

                # Chart options
                col_opt1, col_opt2, col_opt3 = st.columns(3)
                with col_opt1:
                    use_spx_analog = st.checkbox(
                        "Bruk SPX som analog (i stedet for samme ticker)",
                        value=False,
                        key=f"spx_analog_{sel}"
                    )
                with col_opt2:
                    forecast_days = st.slider(
                        "Forecast horisont (dager frem)",
                        min_value=10,
                        max_value=180,
                        value=60,
                        step=10,
                        key=f"forecast_{sel}"
                    )
                with col_opt3:
                    st.caption("Grafer viser 2 år historikk + forecast frem i tid")
                    st.caption("Stiplet linje = analog forecast")

                price_df = load_price_series(sel)
                analog_year = row.get("ActiveAnalogYear", None)
                if analog_year is None:
                    analog_year = row.get("AnalogYear", None)
                if analog_year is None:
                    analog_year = row.get("active_analog_year", None)
                
                # Debug info
                if analog_year is None or (isinstance(analog_year, float) and np.isnan(analog_year)):
                    st.warning(f"⚠️ Ingen ActiveAnalogYear funnet for {sel}. Forecast vil ikke vises. Kjør ranking på nytt.")
                else:
                    st.caption(f"📅 Analog Year: {int(analog_year)}")
                
                next_turn = row.get("NextTurnWindow", None)
                astro_df = load_astro_events(sel)
                pivots_df = load_pivots(sel)

                col_p, col_a = st.columns(2)

                with col_p:
                    if price_df.empty:
                        st.info("📈 Fant ingen prisdata for denne tickeren.")
                        st.caption("Forventet: data/prices_daily.parquet med kolonner ['date','Ticker','close']")
                    else:
                        chart_price = build_price_analog_forecast_chart(
                            price_df,
                            analog_year,
                            next_turn,
                            forecast_days,
                            pivots_df=pivots_df,
                            astro_df=astro_df,
                            use_spx_analog=use_spx_analog
                        )
                        if chart_price is not None:
                            st.altair_chart(chart_price, use_container_width=True)
                            
                            # Legend
                            legend_cols = st.columns(5)
                            with legend_cols[0]:
                                st.markdown("🟢 **Bull Astro**")
                            with legend_cols[1]:
                                st.markdown("🔴 **Bear Astro**")
                            with legend_cols[2]:
                                st.markdown("🔺 **High Pivot**")
                            with legend_cols[3]:
                                st.markdown("🔻 **Low Pivot**")
                            with legend_cols[4]:
                                st.markdown("🟣 **Turn Window**")
                        else:
                            st.info("📈 Kunne ikke generere pris-chart (krever altair)")

                with col_a:
                    if astro_df.empty:
                        st.info("🌟 Fant ingen astro-events for denne tickeren.")
                        st.caption("Forventet: data/astro_events.parquet med kolonner ['ticker','date','bull_score','bear_score',...]")
                    else:
                        last_price_date = pd.to_datetime(price_df["date"]).max() if not price_df.empty else pd.Timestamp.now()
                        chart_astro = build_astro_forecast_chart(
                            astro_df,
                            forecast_days,
                            last_price_date,
                            pivots_df,
                            price_df,
                        )
                        if chart_astro is not None:
                            st.altair_chart(chart_astro, use_container_width=True)
                        else:
                            st.info("🌟 Kunne ikke generere astro-chart (krever altair)")

    # ─────────────────────────────────────────────────────────
    # TAB 2 – SPX/NDX Leaders
    # ─────────────────────────────────────────────────────────
    with tab_leaders:
        st.subheader("SPX/NDX Leaders (Trend + Phase + Astro)")
        
        leaders = df_all[df_all["UniverseGroup"].isin(["SPX", "NDX"])].copy()
        
        if leaders.empty:
            st.info("Ingen SPX/NDX-tickere i datasettet. Run ranking with sp500+ndx100 universe.")
        else:
            # Filter: Tradeable + decent quality
            leaders = leaders[
                (leaders.get("Tradeable", True))
                & (leaders["InvestmentScore"] >= 40)
            ]
            
            leaders = leaders.sort_values(
                ["InvestmentScore", "Total", "MTF"], ascending=[False, False, False]
            ).head(40)

            st.metric("Leaders found", len(leaders))

            show_cols = [
                "Ticker", "UniverseGroup", "Sector",
                "InvestmentScore", "InvestmentRating",
                "PhaseLabel", "PhasePos", "DrawdownATH",
                "MTF", "AstroScore", "AstroGlobal",
                "TFConfluence", "OptionProfile",
                "Regime",
            ]
            show_cols = [c for c in show_cols if c in leaders.columns]

            st.dataframe(
                leaders[show_cols],
                use_container_width=True,
                height=600,
            )

    # ─────────────────────────────────────────────────────────
    # TAB 3 – Sector Heatmap
    # ─────────────────────────────────────────────────────────
    with tab_heatmap:
        st.subheader("Sector × Phase – Heatmap / Overview")

        mat = build_sector_phase_matrix(df)
        
        if mat.empty:
            st.info("Ingen sektor/phase-data å vise.")
        else:
            st.caption("Columns: Count of tickers in each phase per sector, with average InvestmentScore")
            st.dataframe(mat, use_container_width=True, height=600)

    # ─────────────────────────────────────────────────────────
    # TAB 4 – Top Shorts
    # ─────────────────────────────────────────────────────────
    with tab_shorts:
        st.subheader("Top Shorts – ATH + Lav kvalitet + Short-profil")

        shorts = df_all.copy()
        
        # Base filter for short candidates
        shorts = shorts[
            (shorts["PhaseLabel"] == "ATH")
            & (shorts["InvestmentScore"] <= 45)
            & (shorts.get("Tradeable", True))
            & (shorts["DrawdownATH"] >= -20)
        ]

        # Universe filter
        if uni == "SPX+NDX":
            shorts = shorts[shorts["UniverseGroup"].isin(["SPX", "NDX"])]
        elif uni == "Russell/SmallCap":
            shorts = shorts[shorts["UniverseGroup"].isin(["RUT", "OTHER"])]

        shorts = shorts.sort_values(
            ["DrawdownATH", "InvestmentScore"],
            ascending=[True, True],
        ).head(30)

        if shorts.empty:
            st.info("Ingen short-kandidater i universet akkurat nå.")
        else:
            st.metric("Short candidates", len(shorts))
            st.caption("**Kriterier**: ATH fase + InvestmentScore≤45 + Tradeable + DrawdownATH≥-20%")
            
            show_cols = [
                "Ticker", "UniverseGroup", "Sector",
                "InvestmentScore", "InvestmentRating",
                "PhaseLabel", "PhasePos",
                "DrawdownATH",
                "MTF", "AstroScore", "AstroGlobal",
                "TFConfluence", "OptionProfile",
                "Regime",
            ]
            show_cols = [c for c in show_cols if c in shorts.columns]
            
            st.dataframe(
                shorts[show_cols],
                use_container_width=True,
                height=600,
            )


if __name__ == "__main__":
    main()
