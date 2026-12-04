"""Suitability policies per risk profile. Hard limits; strategy targets sit inside them."""
from __future__ import annotations
from .models import Policy

_BASE = {
    "conservative": dict(max_risk=3, max_single=0.25, min_cash=0.05,
                         max_class={"bond": 1.0, "equity": 0.30, "gold": 0.10, "crypto": 0.0}),
    "moderate":     dict(max_risk=4, max_single=0.15, min_cash=0.03,
                         max_class={"bond": 1.0, "equity": 0.60, "gold": 0.15, "crypto": 0.0}),
    "aggressive":   dict(max_risk=5, max_single=0.15, min_cash=0.02,
                         max_class={"bond": 1.0, "equity": 0.80, "gold": 0.15, "crypto": 0.10}),
}

# Strategy target class weights (always inside the hard class limits).
TARGET_CLASS = {
    "conservative": {"bond": 0.55, "equity": 0.20, "gold": 0.08, "crypto": 0.0},
    "moderate":     {"bond": 0.30, "equity": 0.45, "gold": 0.10, "crypto": 0.0},
    "aggressive":   {"bond": 0.15, "equity": 0.62, "gold": 0.08, "crypto": 0.06},
}
TARGET_SINGLE_FRAC = 0.75  # strategy never targets more than 75% of the single-asset limit


def policy_for(profile: str, banned: frozenset = frozenset()) -> Policy:
    b = _BASE[profile]
    return Policy(profile, b["max_risk"], b["max_single"], dict(b["max_class"]), b["min_cash"], frozenset(banned))
