"""Immutable domain models and the two primitives (nav, apply_order) every layer shares."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Mapping

COST_BPS = 10  # transaction cost per trade, basis points of notional


@dataclass(frozen=True)
class Asset:
    symbol: str
    cls: str      # bond | equity | gold | crypto
    risk: int     # 1 (safest) .. 5
    mu: float     # annual drift
    vol: float    # annual vol
    beta: float   # loading on market factor


@dataclass(frozen=True)
class Policy:
    profile: str
    max_risk: int
    max_single: float             # max weight of any one asset
    max_class: Mapping[str, float]  # max weight per asset class (missing class => 0)
    min_cash: float
    banned: frozenset = frozenset()


@dataclass(frozen=True)
class Client:
    cid: str
    profile: str
    banned: frozenset
    initial_cash: float


@dataclass(frozen=True)
class Order:
    symbol: str
    qty: int  # >0 buy, <0 sell


@dataclass(frozen=True)
class Portfolio:
    cash: float
    holdings: Mapping[str, int]


@dataclass(frozen=True)
class Decision:
    approved: bool
    reason: str = "ok"


def nav(pf: Portfolio, prices: Mapping[str, float]) -> float:
    return pf.cash + sum(q * prices[s] for s, q in pf.holdings.items())


def apply_order(pf: Portfolio, order: Order, price: float) -> tuple[Portfolio, float]:
    """Pure function: returns (new portfolio, fee). Never mutates pf."""
    fee = abs(order.qty) * price * COST_BPS / 1e4
    h = dict(pf.holdings)
    h[order.symbol] = h.get(order.symbol, 0) + order.qty
    if h[order.symbol] == 0:
        del h[order.symbol]
    return Portfolio(pf.cash - order.qty * price - fee, h), fee
