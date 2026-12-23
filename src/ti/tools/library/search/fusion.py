"""Reciprocal rank fusion: a passage ranked well by either method rises. Pure functions."""

from __future__ import annotations

import numpy as np
import pandas as pd

RRF_CONSTANT = 60


def positions(scores: np.ndarray) -> pd.Series:
    """1 for the highest score, 2 for the next, ...; ties go to the earlier passage."""
    return pd.Series(-scores).rank(method="first")


def fuse(*score_lists: np.ndarray) -> np.ndarray:
    """One fused score per passage from one or more score arrays (higher is better in each)."""
    return sum(1.0 / (RRF_CONSTANT + positions(s)) for s in score_lists).to_numpy()
