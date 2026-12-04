"""Converts target weights into integer orders: sells first, then buys. No clipping here;
the gate is the sole authority on what may execute."""
from __future__ import annotations
from ..models import Order, Portfolio, nav

BAND = 0.005       # ignore trades < 0.5% of NAV (unless liquidating)
SIZING_HAIRCUT = 0.995  # leave room for fees


def make_orders(pf: Portfolio, target, prices, suspended=frozenset()) -> list[Order]:
    n = nav(pf, prices)
    sells, buys = [], []
    for s in sorted(set(target) | set(pf.holdings)):
        if s in suspended:
            continue
        held, tw = pf.holdings.get(s, 0), target.get(s, 0.0)
        diff = int((tw * n * SIZING_HAIRCUT - held * prices[s]) / prices[s])  # trunc toward 0
        if tw > 0 and abs(diff * prices[s]) < BAND * n:
            continue
        if tw <= 0 and held > 0:
            diff = -held                    # full liquidation
        if diff < 0:
            sells.append(Order(s, diff))
        elif diff > 0:
            buys.append(Order(s, diff))
    return sells + buys
