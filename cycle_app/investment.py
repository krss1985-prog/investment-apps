"""
Investment Score Engine v1
Combines Phase, MTF, Astro, and Analog to create a unified investment rating.
For long-term positioning (12-36 months), not day trading.
"""
from __future__ import annotations

INVEST_WEIGHTS = {
    "phase": 0.35,      # 35% vekt – billig vs dyr (bottom vs ATH)
    "mtf": 0.25,        # 25% vekt – macro cycle position
    "astro": 0.20,      # 20% vekt – astro turn alignment toward 2026
    "analog": 0.20      # 20% vekt – whether analog-year predicted top/bottom
}


def classify_analog_year_label(year: int | None) -> str:
    """
    Returnerer:
      - "Top-Year"
      - "Bottom-Year"
      - "Neutral"
    Basert på kjente historiske markedsfaser.
    """
    if year is None:
        return "Neutral"
    
    top_years = {2000, 2007, 2021, 1987, 1973, 1929, 2015}
    bottom_years = {2002, 2009, 2020, 1974, 1982, 2003, 2011, 2016}

    if year in bottom_years:
        return "Bottom-Year"
    if year in top_years:
        return "Top-Year"

    return "Neutral"


def compute_investment_score(
    phase_label: str,
    phase_pos: float | None,
    drawdown_ath: float | None,
    mtf_score: float,
    astro_score: float,
    analog_year: int | None,
    analog_quality: str,
    next_turn_bias: str,
    weights: dict = None,
) -> dict:
    """
    Beregn InvestmentScore basert på Phase, MTF, Astro og Analog.
    
    Args:
        phase_label: "Bottom" / "Mid" / "ATH" / "Unknown"
        phase_pos: 0-1 (eller None)
        drawdown_ath: % drawdown fra ATH
        mtf_score: 0-100 MTF score
        astro_score: 0-100 Astro score
        analog_year: Aktivt analog år
        analog_quality: "Strong" / "Medium" / "Weak"
        next_turn_bias: "High" / "Low" / "Mixed"
        weights: Custom weights dict (optional)
    
    Returns:
        dict med InvestmentScore, InvestmentRating, og alle sub-scores
    """
    if weights is None:
        weights = INVEST_WEIGHTS

    # 1️⃣ Phase Score
    if phase_label == "Bottom":
        phase_score_val = 100
    elif phase_label == "Mid":
        # Fine-tune based on position in mid-range
        if phase_pos is not None and phase_pos < 0.5:
            phase_score_val = 60  # lower mid-range = better
        else:
            phase_score_val = 45  # upper mid-range
    elif phase_label == "ATH":
        phase_score_val = 15
    else:
        phase_score_val = 50  # Unknown

    # 2️⃣ MTF Score (already 0-100)
    mtf_score_val = max(0, min(100, mtf_score))

    # 3️⃣ Astro Score (already 0-100, but adjust based on turn bias)
    astro_score_val = max(0, min(100, astro_score))
    
    # Boost/penalize based on turn bias
    if next_turn_bias == "High":
        astro_score_val = min(100, astro_score_val * 1.1)  # 10% boost
    elif next_turn_bias == "Low":
        astro_score_val = max(0, astro_score_val * 0.9)  # 10% penalty

    # 4️⃣ Analog Score
    analog_year_label = classify_analog_year_label(analog_year)
    
    if analog_year_label == "Bottom-Year":
        analog_score_val = 100
    elif analog_year_label == "Top-Year":
        analog_score_val = 10
    else:
        analog_score_val = 50
    
    # Adjust based on quality
    if analog_quality == "Strong":
        analog_score_val = analog_score_val * 1.0
    elif analog_quality == "Medium":
        analog_score_val = analog_score_val * 0.85
    else:  # Weak
        analog_score_val = analog_score_val * 0.7

    # Kombiner vekter
    final_score = (
        weights["phase"] * phase_score_val +
        weights["mtf"] * mtf_score_val +
        weights["astro"] * astro_score_val +
        weights["analog"] * analog_score_val
    )

    # Klipp
    final_score = max(0, min(100, final_score))

    # Konklusjon label – justert for bear/oversolgt markeder
    if final_score >= 70:
        rating = "Strong Buy"
    elif final_score >= 45:
        rating = "Buy"
    elif final_score >= 30:
        rating = "Hold"
    elif final_score >= 20:
        rating = "Avoid"
    else:
        rating = "Strong Avoid"

    return {
        "InvestmentScore": round(final_score, 1),
        "InvestmentRating": rating,
        "PhaseScore": round(phase_score_val, 1),
        "MTFScore": round(mtf_score_val, 1),
        "AstroScore": round(astro_score_val, 1),
        "AnalogScore": round(analog_score_val, 1),
        "AnalogYear": analog_year,
        "AnalogYearLabel": analog_year_label,
        "DrawdownATH": drawdown_ath,
        "PhaseLabel": phase_label,
    }
