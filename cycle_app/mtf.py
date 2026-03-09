from __future__ import annotations
import numpy as np
import pandas as _pd
import math
from dataclasses import dataclass


@dataclass
class CycleResult:
    length: int
    phase: float
    score: float
    stability: float
    inversion_rate: float
    next_turn_start: _pd.Timestamp
    next_turn_end: _pd.Timestamp

def _circular_mean(angles: np.ndarray) -> float:
    # mean angle in radians
    s = np.sin(angles).mean()
    c = np.cos(angles).mean()
    return float(math.atan2(s, c))

def _circular_dispersion(angles: np.ndarray) -> float:
    # 0..1 (lower is tighter)
    s = np.sin(angles).mean()
    c = np.cos(angles).mean()
    R = math.sqrt(s*s + c*c)
    return float(1 - R)

def fit_cycles(pivots: _pd.DataFrame, cycle_lengths: list[int], tol_days: int = 3) -> list[CycleResult]:
    """Fit candidate cycle lengths to pivot dates via phase clustering.
    - Convert pivot dates to day counts
    - For each cycle length L, compute phase angles for pivots
    - Good cycle => phases cluster (low circular dispersion)
    Also compute inversion rate: fraction of consecutive pivots that do NOT alternate type.
    """
    if pivots is None or len(pivots) < 8:
        return []

    piv = pivots.sort_values("Date").copy()
    t0 = piv["Date"].iloc[0]
    days = (piv["Date"] - t0).dt.days.astype(int).values

    # inversion rate
    types = piv["Type"].astype(str).values
    inv = 0
    for i in range(1, len(types)):
        if types[i] == types[i-1]:
            inv += 1
    inversion_rate = inv / max(1, (len(types)-1))

    results = []
    for L in cycle_lengths:
        ang = 2 * np.pi * (days % L) / L
        disp = _circular_dispersion(ang)   # low is good
        phase = _circular_mean(ang)
        # score: map dispersion to 0..100
        score = max(0.0, 100.0 * (1.0 - disp))
        # stability: compare first half vs second half phase means
        half = len(ang)//2
        if half >= 3:
            p1 = _circular_mean(ang[:half])
            p2 = _circular_mean(ang[half:])
            # circular distance
            d = abs(math.atan2(math.sin(p2-p1), math.cos(p2-p1)))
            stability = max(0.0, 1.0 - d/np.pi)  # 1 good
        else:
            stability = 0.5

        # Next turn window: find next time the phase hits mean phase (within tol)
        # Approx: next multiple of L adjusted by phase position of last pivot
        last_day = days[-1]
        # target remainder corresponding to phase angle
        target_rem = ( (phase % (2*np.pi)) / (2*np.pi) ) * L
        # compute next k such that (k*L + target_rem) > last_day
        k = math.floor((last_day - target_rem)/L) + 1
        next_center = int(k*L + target_rem)
        center_date = t0 + _pd.Timedelta(days=next_center)
        next_turn_start = center_date - _pd.Timedelta(days=tol_days)
        next_turn_end = center_date + _pd.Timedelta(days=tol_days)

        results.append(CycleResult(
            length=int(L),
            phase=float(phase),
            score=float(score),
            stability=float(stability),
            inversion_rate=float(inversion_rate),
            next_turn_start=next_turn_start,
            next_turn_end=next_turn_end
        ))

    # rank by composite: score * stability * (1 - inversion_penalty)
    # add urgency boost for cycles whose next turn is near
    now = _pd.Timestamp.utcnow().normalize()

    def key(r):
        try:
            days_to = abs((_pd.Timestamp(r.next_turn_start).normalize() - now).days)
            urgency = max(0.3, 1.0 - min(days_to, 60)/60.0)
        except Exception:
            urgency = 1.0
        return r.score * r.stability * (1.0 - 0.5*r.inversion_rate) * urgency

    results.sort(key=key, reverse=True)
    return results
