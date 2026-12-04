"""Deterministic compliance gate. Pure functions only: no I/O, no randomness, no agent input trusted.

violation() is the single measure of non-compliance (sum of excess weights).
Order rule:  BUY  approved iff post-trade violation == 0, or strictly lower than before.
             SELL approved iff it does not worsen violation (so remediation sells are always possible).
Structural rules (no shorts, no negative cash incl. fees, no halted/unknown asset) are absolute.
"""
from __future__ import annotations
from collections import defaultdict
from typing import Mapping
from .models import Asset, Decision, Order, Policy, Portfolio, apply_order, nav

EPS = 1e-9
ATTENTION_FRAC = 0.92  # remediation trigger: act when within 8% of any hard limit


def _weights(pf: Portfolio, prices: Mapping[str, float]):
    n = nav(pf, prices)
    return n, {s: q * prices[s] / n for s, q in pf.holdings.items() if q}


def violation(pf: Portfolio, prices, policy: Policy, universe: Mapping[str, Asset]) -> float:
    n, w = _weights(pf, prices)
    if n <= 0:
        return float("inf")
    v, cls = 0.0, defaultdict(float)
    for s, ws in w.items():
        a = universe[s]
        if s in policy.banned or a.risk > policy.max_risk:
            v += ws                                   # unsuitable asset: whole position is excess
        else:
            v += max(0.0, ws - policy.max_single)
        cls[a.cls] += ws
    for c, ws in cls.items():
        v += max(0.0, ws - policy.max_class.get(c, 0.0))
    return v + max(0.0, policy.min_cash - pf.cash / n)


def check_order(pf: Portfolio, order: Order, prices, policy: Policy, universe,
                suspended=frozenset()) -> Decision:
    s = order.symbol
    if s not in universe:
        return Decision(False, "unknown_asset")
    if order.qty == 0:
        return Decision(False, "zero_qty")
    if s in suspended:
        return Decision(False, "halted")
    if pf.holdings.get(s, 0) + order.qty < 0:
        return Decision(False, "short_sale")
    new, _ = apply_order(pf, order, prices[s])
    if new.cash < -EPS:
        return Decision(False, "insufficient_cash")
    pre, post = violation(pf, prices, policy, universe), violation(new, prices, policy, universe)
    if order.qty > 0:
        ok = post <= EPS or post < pre - EPS
    else:
        ok = post <= pre + EPS
    return Decision(ok, "ok" if ok else "policy_violation")


def check_target(weights: Mapping[str, float], policy: Policy, universe) -> Decision:
    """Proposal-level gate: reject a whole target allocation before any order exists."""
    if any(s not in universe for s in weights):
        return Decision(False, "unknown_asset")
    if any(w < 0 for w in weights.values()):
        return Decision(False, "negative_weight")
    tot = sum(weights.values())
    if tot > 1 + EPS:
        return Decision(False, "leverage")
    pf = Portfolio(1 - tot, {s: w for s, w in weights.items() if w > 0})
    ok = violation(pf, {s: 1.0 for s in universe}, policy, universe) <= EPS
    return Decision(ok, "ok" if ok else "unsuitable_target")


def needs_attention(pf: Portfolio, prices, policy: Policy, universe) -> bool:
    """True if in breach or within the buffer of any hard limit (drift remediation trigger)."""
    n, w = _weights(pf, prices)
    if violation(pf, prices, policy, universe) > EPS:
        return True
    cls = defaultdict(float)
    for s, ws in w.items():
        cls[universe[s].cls] += ws
        if ws > ATTENTION_FRAC * policy.max_single:
            return True
    if any(ws > ATTENTION_FRAC * policy.max_class.get(c, 0.0) for c, ws in cls.items()):
        return True
    return pf.cash / n < policy.min_cash * 1.1


def remediation_orders(pf: Portfolio, prices, policy: Policy, universe, suspended=frozenset()) -> list[Order]:
    """Deterministic forced-liquidation plan owned by compliance (independent of any agent target).
    1) exit banned / over-risk assets  2) trim singles to 90% of limit  3) trim classes to 90%
    4) raise cash if below min_cash buffer.  Halted assets are skipped (cannot trade)."""
    import math
    n, w = _weights(pf, prices)
    held = dict(pf.holdings)
    orders: list[Order] = []

    def sell(sym, qty):
        qty = min(qty, held.get(sym, 0))
        if qty > 0 and sym not in suspended:
            orders.append(Order(sym, -qty)); held[sym] -= qty

    for sym in sorted(held):
        a = universe[sym]
        if sym in policy.banned or a.risk > policy.max_risk:
            sell(sym, held[sym])
    for sym in sorted(held):
        if held[sym] and w[sym] > policy.max_single:
            sell(sym, math.ceil((w[sym] - 0.9 * policy.max_single) * n / prices[sym]))
    cls = defaultdict(float)
    for sym, q in held.items():
        cls[universe[sym].cls] += q * prices[sym] / n
    for c, cw in cls.items():
        lim = policy.max_class.get(c, 0.0)
        if cw > lim:
            need = cw - 0.9 * lim
            for sym in sorted((x for x in held if universe[x].cls == c), key=lambda x: -held[x] * prices[x]):
                qty = min(held[sym], math.ceil(need * n / prices[sym]))
                sell(sym, qty); need -= qty * prices[sym] / n
                if need <= 0:
                    break
    cash_w = (pf.cash + sum(-o.qty * prices[o.symbol] for o in orders)) / n
    if cash_w < policy.min_cash * 1.1:
        need = (policy.min_cash * 1.5 - cash_w) * n
        for sym in sorted(held, key=lambda x: -held[x] * prices[x]):
            if need <= 0:
                break
            qty = min(held[sym], math.ceil(need / prices[sym])); sell(sym, qty); need -= qty * prices[sym]
    return orders
