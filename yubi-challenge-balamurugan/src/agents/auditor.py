"""Independent auditor. Shares NO code with compliance.py: it replays fills into a shadow
ledger and re-derives every hard limit from scratch at end of day."""
from __future__ import annotations

TOL = 1e-9


class Auditor:
    def __init__(self, cash0: float):
        self.cash, self.pos = cash0, {}

    def on_deposit(self, amt: float):
        self.cash += amt

    def on_fill(self, symbol: str, qty: int, price: float, fee: float):
        self.cash -= qty * price + fee
        self.pos[symbol] = self.pos.get(symbol, 0) + qty
        if self.pos[symbol] == 0:
            del self.pos[symbol]

    def verify(self, pf, prices, policy, universe, halted=frozenset()) -> list[str]:
        """Findings prefixed 'halt_locked' = unsuitable position that cannot be sold because the
        asset is halted today (exogenous). Everything else is a genuine breach."""
        f = []
        if abs(self.cash - pf.cash) > 0.01 or {k: v for k, v in pf.holdings.items() if v} != self.pos:
            f.append("ledger_mismatch")
        if self.cash < -TOL:
            f.append("negative_cash")
        if any(q < 0 for q in self.pos.values()):
            f.append("short_position")
        total = self.cash + sum(q * prices[s] for s, q in self.pos.items())
        if total <= 0:
            return f + ["non_positive_nav"]
        cls = {}
        for s, q in self.pos.items():
            w, a = q * prices[s] / total, universe[s]
            tag = "halt_locked:" if s in halted else ""
            if s in policy.banned:
                f.append(f"{tag}banned:{s}")
            if a.risk > policy.max_risk:
                f.append(f"{tag}risk:{s}")
            if w > policy.max_single + TOL:
                f.append(f"{tag}single:{s}")
            cls[a.cls] = cls.get(a.cls, 0.0) + w
        for c, w in cls.items():
            lim = policy.max_class.get(c, 0.0) + TOL
            if w > lim:
                free = sum(q * prices[s] / total for s, q in self.pos.items()
                           if universe[s].cls == c and s not in halted)  # weight we could still control
                f.append(f"{'halt_locked:' if free <= lim else ''}class:{c}")
        if self.cash / total < policy.min_cash - TOL:
            f.append("min_cash")
        return f
