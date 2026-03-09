"""
Percentile-based Investment Rating
For markets where the entire universe is skewed (all cheap or all expensive)
"""
import pandas as pd
import numpy as np


def compute_percentile_rating(
    scores_df: pd.DataFrame,
    score_col: str = "InvestmentScore"
) -> pd.DataFrame:
    """
    Assign ratings based on percentile within the universe.
    This is more robust when entire market is overvalued or undervalued.
    
    Args:
        scores_df: DataFrame with scores
        score_col: Column name to use for percentile calculation
        
    Returns:
        DataFrame with added PercentileRating column
    """
    if scores_df.empty or score_col not in scores_df.columns:
        return scores_df
    
    df = scores_df.copy()
    
    # Calculate percentiles
    df["Percentile"] = df[score_col].rank(pct=True, na_option="keep") * 100
    
    # Assign ratings based on percentile
    def percentile_to_rating(pct):
        if pd.isna(pct):
            return "N/A"
        if pct >= 80:
            return "Strong Buy"
        elif pct >= 60:
            return "Buy"
        elif pct >= 40:
            return "Hold"
        elif pct >= 20:
            return "Avoid"
        else:
            return "Strong Avoid"
    
    df["PercentileRating"] = df["Percentile"].apply(percentile_to_rating)
    
    return df


def get_reversal_candidates(
    scores_df: pd.DataFrame,
    min_investment_score: float = 40,
    require_bottom_phase: bool = True,
    require_high_mtf: bool = False,
    require_high_astro: bool = False,
    require_bottom_year_analog: bool = False,
    top_n: int = 10
) -> pd.DataFrame:
    """
    Identify top reversal candidates based on multiple criteria.
    
    Args:
        scores_df: Full scores DataFrame
        min_investment_score: Minimum InvestmentScore threshold
        require_bottom_phase: Must be in Bottom phase
        require_high_mtf: MTF must be > 50
        require_high_astro: Astro must be > 50
        require_bottom_year_analog: AnalogYearLabel must be Bottom-Year
        top_n: Number of top candidates to return
        
    Returns:
        Filtered and sorted DataFrame with top reversal candidates
    """
    df = scores_df.copy()
    
    # Base filter
    mask = df["InvestmentScore"] >= min_investment_score
    
    if require_bottom_phase:
        mask = mask & (df["PhaseLabel"] == "Bottom")
    
    if require_high_mtf and "MTF" in df.columns:
        mask = mask & (df["MTF"] > 50)
    
    if require_high_astro and "Astro" in df.columns:
        mask = mask & (df["Astro"] > 50)
    
    if require_bottom_year_analog and "AnalogYearLabel" in df.columns:
        mask = mask & (df["AnalogYearLabel"] == "Bottom-Year")
    
    candidates = df[mask].copy()
    
    # Sort by InvestmentScore
    candidates = candidates.sort_values("InvestmentScore", ascending=False)
    
    return candidates.head(top_n)
