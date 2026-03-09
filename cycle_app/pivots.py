from __future__ import annotations
import numpy as np
import pandas as _pd
from scipy.signal import argrelextrema

def detect_pivots(df: _pd.DataFrame, order: int = 5, min_sep: int = 5):
    """Detect swing highs/lows on Close using local extrema.
    Returns pivot dataframe with columns: Date, Close, type ('H'/'L').
    """
    x = df["Close"].astype(float).values
    idx_high = argrelextrema(x, np.greater_equal, order=order)[0]
    idx_low  = argrelextrema(x, np.less_equal, order=order)[0]

    piv = []
    for i in idx_high:
        piv.append((df.iloc[i]["Date"], float(df.iloc[i]["Close"]), "H"))
    for i in idx_low:
        piv.append((df.iloc[i]["Date"], float(df.iloc[i]["Close"]), "L"))
    piv = sorted(piv, key=lambda t: t[0])

    # enforce alternation + min separation
    out = []
    last_i = None
    last_type = None
    for d, c, t in piv:
        if last_i is not None:
            if (d - out[-1][0]).days < min_sep:
                # keep the more extreme pivot if same type
                if t == out[-1][2]:
                    if (t == "H" and c > out[-1][1]) or (t == "L" and c < out[-1][1]):
                        out[-1] = (d, c, t)
                continue
            # if same type, keep stronger
            if t == last_type:
                if (t == "H" and c > out[-1][1]) or (t == "L" and c < out[-1][1]):
                    out[-1] = (d, c, t)
                continue
        out.append((d, c, t))
        last_i = d
        last_type = t

    piv_df = _pd.DataFrame(out, columns=["Date","Close","Type"])
    return piv_df
