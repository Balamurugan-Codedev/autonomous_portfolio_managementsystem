"""Seeded market simulator: one-factor model, circuit limits, crash window, trading halts."""
from __future__ import annotations
import math, random
from .models import Asset

UNIVERSE = {a.symbol: a for a in [
    Asset("GSEC10",   "bond",   1, 0.07, 0.04, 0.05),
    Asset("CORPAAA",  "bond",   2, 0.08, 0.05, 0.10),
    Asset("CORPBBB",  "bond",   3, 0.095, 0.09, 0.25),
    Asset("NIFTYIDX", "equity", 3, 0.12, 0.16, 0.90),
    Asset("IT_IDX",   "equity", 3, 0.13, 0.22, 1.00),
    Asset("BANKIDX",  "equity", 4, 0.13, 0.24, 1.10),
    Asset("SMALLCAP", "equity", 4, 0.15, 0.28, 1.20),
    Asset("EMERGING", "equity", 4, 0.10, 0.22, 1.00),
    Asset("GOLDETF",  "gold",   2, 0.08, 0.14, -0.10),
    Asset("BTC",      "crypto", 5, 0.30, 0.60, 2.50),
]}
CIRCUIT = 0.08  # max |daily return| per asset


class Market:
    def __init__(self, seed: int = 42, days: int = 504, crash=(300, 312), n_halts: int = 8):
        rng = random.Random(seed)
        syms = list(UNIVERSE)
        self.days = days
        self.halts = [[] for _ in range(days + 1)]
        for _ in range(n_halts):
            s, start, ln = rng.choice(syms), rng.randint(5, days - 10), rng.randint(3, 6)
            for d in range(start, min(days + 1, start + ln)):
                self.halts[d].append(s)
        self.suspended = [frozenset(h) for h in self.halts]
        px = {s: 100.0 for s in syms}
        self.prices = [dict(px)]
        for d in range(1, days + 1):
            f = rng.gauss(-0.03, 0.01) if crash[0] <= d <= crash[1] else rng.gauss(0.0003, 0.007)
            nxt = {}
            for s in syms:
                a = UNIVERSE[s]
                r = a.beta * f + rng.gauss(a.mu / 252, a.vol / math.sqrt(252) * 0.6)
                r = max(-CIRCUIT, min(CIRCUIT, r))
                if s in self.suspended[d]:
                    r = 0.0  # halted: price frozen, no trading
                nxt[s] = round(px[s] * (1 + r), 4)
            px = nxt
            self.prices.append(dict(px))
