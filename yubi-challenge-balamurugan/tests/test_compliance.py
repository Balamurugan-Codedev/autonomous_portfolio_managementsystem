import random
import pytest
from src.compliance import check_order, check_target, needs_attention, violation
from src.execution import execute
from src.market import UNIVERSE
from src.models import Order, Portfolio, nav
from src.policy import policy_for

P = {s: 100.0 for s in UNIVERSE}
MOD = policy_for("moderate")
CON = policy_for("conservative")
AGG = policy_for("aggressive")


def pf(cash=1_000_000.0, **h):
    return Portfolio(cash, h)


def ok(p, o, pol=MOD, susp=frozenset()):
    return check_order(p, o, P, pol, UNIVERSE, susp)


def test_basic_buy_ok():
    assert ok(pf(), Order("NIFTYIDX", 500)).approved           # 5% of NAV


def test_no_short_sale():
    assert ok(pf(), Order("NIFTYIDX", -1)).reason == "short_sale"


def test_no_negative_cash_including_fee():
    p = pf(cash=10_000.0)
    assert ok(p, Order("GSEC10", 100)).reason == "insufficient_cash"   # 10,000 + fee > cash


def test_leverage_blocked_even_if_policy_fine():
    assert ok(pf(cash=1000.0), Order("GSEC10", 50)).reason == "insufficient_cash"


def test_single_asset_limit():
    assert not ok(pf(), Order("NIFTYIDX", 2000)).approved       # 20% > 15%


def test_class_limit():
    p = pf(cash=0.0 + 400_000, NIFTYIDX=1500, IT_IDX=1500, BANKIDX=1500, SMALLCAP=1500)  # 60% equity
    assert not ok(p, Order("EMERGING", 100)).approved


def test_banned_asset_blocked():
    pol = policy_for("moderate", frozenset({"BANKIDX"}))
    assert not ok(pf(), Order("BANKIDX", 10), pol).approved


def test_risk_level_blocked_for_conservative():
    assert not ok(pf(), Order("SMALLCAP", 10), CON).approved    # risk 4 > 3
    assert not ok(pf(), Order("BTC", 10), AGG if False else MOD).approved  # crypto class cap 0


def test_crypto_only_for_aggressive_and_capped():
    assert ok(pf(), Order("BTC", 500), AGG).approved            # 5%
    assert not ok(pf(), Order("BTC", 1200), AGG).approved       # 12% > class 10%


def test_min_cash_enforced():
    p = pf(cash=40_000.0, GSEC10=5000, CORPAAA=4000)            # cash 4% ; moderate min 3%
    assert not ok(p, Order("CORPBBB", 120)).approved            # would push cash <3%


def test_halted_asset_blocked():
    assert ok(pf(), Order("GSEC10", 10), susp=frozenset({"GSEC10"})).reason == "halted"


def test_unknown_and_zero():
    assert ok(pf(), Order("FOO", 1)).reason == "unknown_asset"
    assert ok(pf(), Order("GSEC10", 0)).reason == "zero_qty"


def test_remediation_sell_allowed_and_buy_during_breach_blocked():
    p = pf(cash=0.0 + 100_000, BTC=9000)                        # 90% BTC for moderate: massive breach
    assert ok(p, Order("BTC", -5000)).approved                  # reducing breach
    assert not ok(p, Order("GSEC10", 100)).approved             # cannot buy while in breach unless improving


def test_atomic_rejection_returns_same_object():
    p = pf()
    q, d, fee = execute(p, Order("BTC", 10_000), P, MOD, UNIVERSE)
    assert q is p and not d.approved and fee == 0.0


def test_fee_charged_on_fill():
    p = pf()
    q, d, fee = execute(p, Order("GSEC10", 100), P, MOD, UNIVERSE)
    assert d.approved and fee == pytest.approx(10.0)
    assert q.cash == pytest.approx(1_000_000 - 10_000 - 10)


@pytest.mark.parametrize("w,reason", [
    ({"NIFTYIDX": -0.1}, "negative_weight"),
    ({"GSEC10": 0.6, "CORPAAA": 0.6}, "leverage"),
    ({"BTC": 1.0}, "unsuitable_target"),
    ({"FOO": 0.1}, "unknown_asset"),
])
def test_check_target_rejects(w, reason):
    assert check_target(w, MOD, UNIVERSE).reason == reason


def test_check_target_accepts_legal():
    assert check_target({"NIFTYIDX": 0.1, "GSEC10": 0.1}, MOD, UNIVERSE).approved


def test_needs_attention_near_limit():
    near = pf(cash=0.0 + 800_000, NIFTYIDX=1450)                # ~15.4%? weight
    p = Portfolio(800_000.0, {"NIFTYIDX": 1400})                # 14/94 -> ~14.9% of NAV >0.92*15%
    assert needs_attention(p, P, MOD, UNIVERSE)


def test_fuzz_gate_is_closed_under_random_orders():
    """Invariant: starting compliant, NO sequence of random orders can create a violation."""
    rng = random.Random(7)
    syms = list(UNIVERSE)
    for pol in (CON, MOD, AGG, policy_for("moderate", frozenset({"BANKIDX", "EMERGING"}))):
        p = pf()
        for _ in range(4000):
            px = {s: round(rng.uniform(50, 150), 2) for s in syms}   # prices wander freely
            if violation(p, px, pol, UNIVERSE) > 1e-9:               # passive drift: only allow reductions
                pass
            o = Order(rng.choice(syms), rng.randint(-3000, 3000))
            before = violation(p, px, pol, UNIVERSE)
            p, d, _ = execute(p, o, px, pol, UNIVERSE)
            after = violation(p, px, pol, UNIVERSE)
            assert p.cash >= -1e-9 and all(q >= 0 for q in p.holdings.values())
            assert after <= before + 1e-9                            # gate never worsens compliance


def test_remediation_orders_cure_breach_deterministically():
    from src.compliance import remediation_orders
    pol = policy_for("conservative")
    p = Portfolio(50_000.0, {"BTC": 3000, "SMALLCAP": 2000, "NIFTYIDX": 4000, "GSEC10": 1000})
    for o in remediation_orders(p, P, pol, UNIVERSE):
        p, d, _ = execute(p, o, P, pol, UNIVERSE)
        assert d.approved
    assert violation(p, P, pol, UNIVERSE) <= 1e-9
    assert remediation_orders(p, P, pol, UNIVERSE) == remediation_orders(p, P, pol, UNIVERSE)


def test_remediation_skips_halted_assets():
    from src.compliance import remediation_orders
    p = Portfolio(100_000.0, {"BTC": 3000})
    assert all(o.symbol != "BTC" for o in remediation_orders(p, P, MOD, UNIVERSE, frozenset({"BTC"})))
