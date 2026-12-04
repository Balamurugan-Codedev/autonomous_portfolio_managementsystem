"""Strategy agent: proposes target weights. Rule-based, deterministic. Untrusted by design:
its output always passes through the proposal gate and the order gate."""
from __future__ import annotations
from ..policy import TARGET_CLASS, TARGET_SINGLE_FRAC

MOM_DAYS, TILT = 60, 2.0


class StrategyAgent:
    def propose(self, policy, universe, prices_hist, day: int) -> dict[str, float]:
        cur, past = prices_hist[day], prices_hist[max(0, day - MOM_DAYS)]
        derisk = self._regime_derisk(prices_hist, day)
        cap = TARGET_SINGLE_FRAC * policy.max_single
        out: dict[str, float] = {}
        for cls, cw in TARGET_CLASS[policy.profile].items():
            elig = [s for s, a in universe.items()
                    if a.cls == cls and a.risk <= policy.max_risk and s not in policy.banned]
            if not elig or cw <= 0:
                continue
            if cls in ("equity", "crypto") and derisk:
                cw *= 0.7
            raw = {s: 1 + max(-0.3, min(0.3, TILT * (cur[s] / past[s] - 1))) for s in elig}
            tot = sum(raw.values())
            for s in elig:
                out[s] = min(cap, cw * raw[s] / tot)   # leftover stays in cash
        return out

    @staticmethod
    def _regime_derisk(hist, day: int) -> bool:
        lo = max(0, day - 60)
        peak = max(hist[d]["NIFTYIDX"] for d in range(lo, day + 1))
        return hist[day]["NIFTYIDX"] / peak - 1 < -0.08


class RogueStrategyAgent:
    """Adversarial test double: emits illegal proposals to prove the gates hold."""
    def __init__(self, rng):
        self.rng = rng

    def propose(self, policy, universe, prices_hist, day):
        k = self.rng.randint(0, 4)
        if k == 0:
            return {"BTC": 1.0}                                   # unsuitable + concentration
        if k == 1:
            return {s: 0.3 for s in universe}                      # leverage (sum 3.0)
        if k == 2:
            return {"NIFTYIDX": -0.5, "GSEC10": 1.2}               # short + leverage
        if k == 3 and policy.banned:
            return {sorted(policy.banned)[0]: 0.10}                # banned asset
        return {"SMALLCAP": 0.9, "BANKIDX": 0.1}                   # concentration
