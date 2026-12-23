"""SYNTHETIC data shaped like Google Trends exports, with a known answer.

Nothing here comes from Google. A "true" daily interest series is invented, then
cut into overlapping windows. Each window is rescaled so its own maximum is 100
and rounded to whole numbers, as Trends does. The weekly reference is the same
series averaged by week (weeks start on Sunday) and rescaled the same way.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

TERM = "synthetic term"
START = dt.date(2025, 1, 5)          # a Sunday


def truth(seed: int, days: int = 364) -> pd.Series:
    rng = np.random.default_rng(seed)
    t = np.arange(days)
    level = 40 + 12 * np.sin(2 * np.pi * t / 365) + t * 0.03
    weekly = 6 * np.sin(2 * np.pi * t / 7)
    noise = rng.normal(0, 2.5, days)
    spikes = sum(rng.uniform(20, 60) * np.exp(-0.5 * ((t - centre) / 3) ** 2)
                 for centre in rng.choice(days, size=4, replace=False))
    return pd.Series(np.clip(level + weekly + noise + spikes, 1, None),
                     index=pd.date_range(START, periods=days, freq="D"), name=TERM)


def as_trends(window: pd.Series) -> pd.Series:
    return (100 * window / window.max()).round()


def chunks(series: pd.Series, length: int = 75, overlap: int = 15, noise: float = 0.0,
           seed: int = 0) -> list[pd.DataFrame]:
    """`noise` stands for Trends sampling: each window sees the series slightly differently."""
    rng = np.random.default_rng(1000 + seed)
    out, first = [], 0
    while True:
        window = series.iloc[first:first + length]
        window = window * np.clip(1 + rng.normal(0, noise, len(window)), 0.2, None)
        out.append(as_trends(window).to_frame())
        if first + length >= len(series):
            return out
        first += length - overlap


def weekly_reference(series: pd.Series) -> pd.DataFrame:
    full = series.iloc[: len(series) // 7 * 7]
    means = full.groupby(np.arange(len(full)) // 7).mean()
    means.index = full.index[::7]
    return as_trends(means).to_frame(TERM)


def write_csv(frame: pd.DataFrame, path, column: str = "Day") -> None:
    """Write in the shape of a Trends multiTimeline export."""
    with open(path, "w", newline="") as fh:
        fh.write("Category: All categories\n\n")
        fh.write(f"{column},{TERM}: (United Kingdom)\n")
        for day, value in frame[TERM].items():
            fh.write(f"{day.date().isoformat()},{int(value)}\n")


def error_pct(estimate: pd.Series, real: pd.Series) -> float:
    """Mean absolute percentage error after fitting ONE overall scale to the truth.

    Trends never gives the real level, only its shape, so both methods get the
    same single free scale. What is left is error in the shape.
    """
    real = real.loc[estimate.index]
    scale = float(np.median(real / estimate.replace(0, np.nan)))
    return float((100 * (estimate * scale - real).abs() / real).mean())
