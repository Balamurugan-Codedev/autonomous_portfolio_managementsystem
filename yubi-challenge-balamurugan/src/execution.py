"""Atomic executor: the ONLY code path that changes a portfolio, and only via the gate."""
from __future__ import annotations
from .compliance import check_order
from .models import Decision, Order, Portfolio, apply_order


def execute(pf: Portfolio, order: Order, prices, policy, universe, suspended=frozenset()):
    """Returns (portfolio, decision, fee). A rejected order returns the SAME portfolio object."""
    d = check_order(pf, order, prices, policy, universe, suspended)
    if not d.approved:
        return pf, d, 0.0
    new, fee = apply_order(pf, order, prices[order.symbol])
    return new, d, fee
