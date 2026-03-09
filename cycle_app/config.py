from dataclasses import dataclass

@dataclass
class AppConfig:
    # default universe
    universe: str = "sp500+ndx100"

    # history / windows
    years: int = 25
    lookback_days: int = 180
    forward_days: int = 60

    # pivot detection
    pivot_order: int = 5     # local extrema window for argrelextrema
    min_pivot_separation: int = 5  # days

    # cycle testing (days)
    cycle_lengths = (14, 18, 20, 27, 30, 36, 40, 45, 54, 60, 72, 90, 108, 120, 144, 180, 240, 360, 540, 720)

    # tolerance
    turn_tolerance_days: int = 3

    # astro
    aspect_orb_deg: float = 2.0
    aspects = (0, 60, 90, 120, 180)
    planets = ("Sun","Moon","Mercury","Venus","Mars","Jupiter","Saturn","Uranus","Neptune","Pluto")
    astro_time_utc: str = "00:00"
    # Benchmarks for common universes (used for relative-strength calculations)
    benchmark_by_universe: dict = None

    # explicit benchmark choice (can be overridden per-universe in UI)
    benchmark: str = "QQQ"

    # Sector ETF mapping (sector -> ETF ticker) for sector-regime diagnostics
    sector_etfs: dict = None

    def __post_init__(self):
        if self.benchmark_by_universe is None:
            self.benchmark_by_universe = {
                "ndx100": "QQQ",
                "nasdaq100": "QQQ",
                "ndx": "QQQ",
                "sp500": "SPY",
                "spx": "SPY",
                "russell2000": "IWM",
                "russell1000": "IWB",
                "obx": "OSEBX",
            }
        if self.sector_etfs is None:
            # common US sector ETFs (fallbacks)
            self.sector_etfs = {
                "Technology": "XLK",
                "Communication Services": "XLC",
                "Consumer Discretionary": "XLY",
                "Consumer Staples": "XLP",
                "Financials": "XLF",
                "Health Care": "XLV",
                "Industrials": "XLI",
                "Materials": "XLB",
                "Real Estate": "XLRE",
                "Utilities": "XLU",
                "Energy": "XLE",
            }
