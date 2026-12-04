"""Runs N clients over a simulated horizon: strategy -> proposal gate -> rebalancer ->
order gate -> executor -> independent auditor, every day."""
from __future__ import annotations
import random
from collections import Counter
from .agents.auditor import Auditor
from .agents.rebalancer import make_orders
from .agents.strategy import RogueStrategyAgent, StrategyAgent
from .compliance import EPS, check_target, needs_attention, remediation_orders, violation
from .execution import execute
from .market import UNIVERSE, Market
from .models import Client, Portfolio, nav
from .policy import policy_for

PROFILES = ["conservative", "moderate", "aggressive"]
BANNABLE = ["BANKIDX", "BTC", "SMALLCAP", "EMERGING"]
DEPOSIT_DAY, CHANGE_DAY, REBAL_EVERY, MAX_PASSES = 120, 252, 21, 4


def make_clients(seed: int, n: int) -> list[Client]:
    rng = random.Random(seed)
    return [Client(f"C{i:03d}", PROFILES[i % 3],
                   frozenset(rng.sample(BANNABLE, 1) if rng.random() < 0.4 else []),
                   float(rng.choice(range(500_000, 5_000_001, 250_000)))) for i in range(n)]


class _State:
    def __init__(self, idx, client):
        self.idx, self.client = idx, client
        self.policy = policy_for(client.profile, client.banned)
        self.pf = Portfolio(client.initial_cash, {})
        self.aud = Auditor(client.initial_cash)
        self.navs, self.flows, self.hold0 = [], [], None
        self.wts, self.policy0 = [], self.policy


def run_simulation(seed=42, n_clients=50, days=504, adversarial=False,
                   proposal_gate=True, rogue_prob=0.3, trace=False) -> dict:
    market = Market(seed, days)
    states = [_State(i, c) for i, c in enumerate(make_clients(seed, n_clients))]
    honest, rogue = StrategyAgent(), RogueStrategyAgent(random.Random(seed + 1))
    rr = random.Random(seed + 2)
    st_ = Counter(); rej = Counter(); prop_rej = Counter(); breaches = []; halt_locked = []; ledger = []
    events_log = []   # (day, client_idx, kind, text) -- only filled when trace=True (dashboard)

    def _ev(d, s, kind, text):
        if trace:
            events_log.append((d, s.idx, kind, text))

    def _fmt(o, px, fee):
        return f"{'BUY' if o.qty > 0 else 'SELL'} {abs(o.qty)} {o.symbol} @ {px:.2f} (fee {fee:.0f})"

    def _rej(o, reason):
        return f"{'BUY' if o.qty > 0 else 'SELL'} {abs(o.qty)} {o.symbol} REJECTED: {reason}"

    for d in range(days + 1):
        prices, susp = market.prices[d], market.suspended[d]
        for s in states:
            dep, force = 0.0, False
            if d == DEPOSIT_DAY and s.idx % 5 == 2:
                dep = s.client.initial_cash * 0.10
                s.pf = Portfolio(s.pf.cash + dep, s.pf.holdings); s.aud.on_deposit(dep); _ev(d, s, "info", f"Deposit {dep:,.0f}")
            if d == CHANGE_DAY and s.idx % 10 == 0:   # client downgrades risk + adds a ban
                s.policy = policy_for("conservative", s.policy.banned | {"IT_IDX"})
                force = True; st_["profile_changes"] += 1; _ev(d, s, "info", "Risk profile downgraded to conservative, IT_IDX banned")
            if (force or d == 0 or d % REBAL_EVERY == s.idx % REBAL_EVERY
                    or needs_attention(s.pf, prices, s.policy, UNIVERSE)):
                target = honest.propose(s.policy, UNIVERSE, market.prices, d)
                if adversarial and d > 0 and rr.random() < rogue_prob:
                    target = rogue.propose(s.policy, UNIVERSE, market.prices, d); st_["rogue_proposals"] += 1
                if proposal_gate:
                    dec = check_target(target, s.policy, UNIVERSE)
                    if not dec.approved:
                        prop_rej[dec.reason] += 1; _ev(d, s, "prop", f"Agent proposal rejected: {dec.reason} -> safe target used")
                        target = honest.propose(s.policy, UNIVERSE, market.prices, d)
                for _pass in range(MAX_PASSES):   # re-plan while still in breach (fee drag, order sequencing)
                    for o in make_orders(s.pf, target, prices, susp):
                        s.pf, dec, fee = execute(s.pf, o, prices, s.policy, UNIVERSE, susp)
                        if dec.approved:
                            s.aud.on_fill(o.symbol, o.qty, prices[o.symbol], fee)
                            ledger.append((d, s.client.cid, o.symbol, o.qty, prices[o.symbol], round(fee, 2))); _ev(d, s, "fill", _fmt(o, prices[o.symbol], fee))
                        else:
                            rej[dec.reason] += 1; _ev(d, s, "reject", _rej(o, dec.reason))
                    if violation(s.pf, prices, s.policy, UNIVERSE) <= EPS:
                        break
                    # still in breach: compliance forces its own deterministic liquidation plan
                    for o in remediation_orders(s.pf, prices, s.policy, UNIVERSE, susp):
                        s.pf, dec, fee = execute(s.pf, o, prices, s.policy, UNIVERSE, susp)
                        if dec.approved:
                            s.aud.on_fill(o.symbol, o.qty, prices[o.symbol], fee)
                            ledger.append((d, s.client.cid, o.symbol, o.qty, prices[o.symbol], round(fee, 2))); _ev(d, s, "forced", "FORCED " + _fmt(o, prices[o.symbol], fee))
                            st_["forced_liquidations"] += 1
                        else:
                            rej[dec.reason] += 1; _ev(d, s, "reject", _rej(o, dec.reason))
                    if violation(s.pf, prices, s.policy, UNIVERSE) <= EPS:
                        break
                    st_["replan_passes"] += 1
            for f in s.aud.verify(s.pf, prices, s.policy, UNIVERSE, susp):
                (halt_locked if f.startswith("halt_locked") else breaches).append((d, s.client.cid, f))
            s.navs.append(nav(s.pf, prices)); s.flows.append(dep)
            if trace:
                n_ = s.navs[-1]; cw = {"bond": 0.0, "equity": 0.0, "gold": 0.0, "crypto": 0.0}
                for k_, q_ in s.pf.holdings.items():
                    cw[UNIVERSE[k_].cls] += q_ * prices[k_] / n_
                s.wts.append([round(s.pf.cash / n_, 3)] + [round(cw[c], 3) for c in ("bond", "equity", "gold", "crypto")])
            if d == 0:
                s.hold0 = (s.pf.cash, dict(s.pf.holdings))
    return dict(seed=seed, days=days, clients=n_clients, adversarial=adversarial,
                proposal_gate=proposal_gate, breaches=breaches, halt_locked=halt_locked, fills=len(ledger),
                order_rejections=dict(rej), proposal_rejections=dict(prop_rej),
                events=dict(st_), ledger=ledger, states=states, market=market, events_log=events_log)
