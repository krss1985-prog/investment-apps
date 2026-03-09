"""
Universe loader and tagging for SPX/NDX/RUT membership.
Loads ticker lists from CSV files with fallback to hardcoded core tickers.
"""
import os
import pandas as pd


def _load_index_csv(path: str, col: str = "Ticker") -> list[str]:
    """Load ticker list from CSV file."""
    if not os.path.exists(path):
        return []
    try:
        df = pd.read_csv(path)
        if col not in df.columns:
            # Try first column
            col = df.columns[0]
        tickers = (
            df[col]
            .astype(str)
            .str.upper()
            .str.strip()
            .str.replace(" ", "", regex=False)
            .str.replace(".", "-", regex=False)
            .tolist()
        )
        return sorted(set(t for t in tickers if t and t != "NAN"))
    except Exception:
        return []


def load_universe_sets() -> dict[str, set[str]]:
    """
    Returns dict with three sets: 'SPX', 'NDX', 'RUT'
    
    Looks for CSV files in data/ folder:
      - data/spx_members.csv
      - data/ndx_members.csv
      - data/rut_members.csv
    
    Falls back to core tickers if files don't exist.
    """
    spx = set(_load_index_csv("data/spx_members.csv"))
    ndx = set(_load_index_csv("data/ndx_members.csv"))
    rut = set(_load_index_csv("data/rut_members.csv"))

    # Fallback to core tickers if CSV files don't exist
    if not spx:
        spx = {
            "AAPL", "MSFT", "NVDA", "AMZN", "META",
            "GOOGL", "GOOG", "TSLA", "AVGO", "BRK-B",
            "UNH", "JPM", "V", "LLY", "XOM",
            "WMT", "MA", "PG", "JNJ", "HD",
            "COST", "MRK", "ABBV", "CRM", "NFLX",
            "BAC", "CVX", "KO", "PEP", "ADBE",
        }
    
    if not ndx:
        ndx = {
            "AAPL", "MSFT", "NVDA", "AMZN", "META",
            "GOOGL", "GOOG", "TSLA", "AVGO", "ADBE",
            "NFLX", "AMD", "INTC", "CSCO", "QCOM",
            "PDD", "CMCSA", "TXN", "AMGN", "HON",
            "INTU", "AMAT", "BKNG", "ISRG", "ADP",
        }
    
    # RUT typically loaded from Russell 2000 screener in main app
    # Keep empty as fallback - will be tagged as OTHER
    if not rut:
        rut = set()

    return {"SPX": spx, "NDX": ndx, "RUT": rut}


def tag_universe_groups(scores_df: pd.DataFrame) -> pd.DataFrame:
    """
    Add universe tagging columns to scores DataFrame:
      - UniverseGroup: 'SPX', 'NDX', 'RUT', 'OTHER'
      - IsSPX, IsNDX, IsRUT: boolean flags
    
    Priority: SPX > NDX > RUT > OTHER
    (A ticker in both SPX and NDX will be tagged as SPX)
    """
    sets = load_universe_sets()
    spx, ndx, rut = sets["SPX"], sets["NDX"], sets["RUT"]

    df = scores_df.copy()
    
    # Ensure Ticker column exists
    if "Ticker" not in df.columns:
        raise ValueError("scores_df must have a 'Ticker' column")
    
    tick = df["Ticker"].astype(str).str.upper().str.strip()

    df["IsSPX"] = tick.isin(spx)
    df["IsNDX"] = tick.isin(ndx)
    df["IsRUT"] = tick.isin(rut)

    def _group(is_spx, is_ndx, is_rut):
        if is_spx:
            return "SPX"
        if is_ndx:
            return "NDX"
        if is_rut:
            return "RUT"
        return "OTHER"

    df["UniverseGroup"] = df.apply(
        lambda row: _group(row["IsSPX"], row["IsNDX"], row["IsRUT"]),
        axis=1,
    )

    return df
