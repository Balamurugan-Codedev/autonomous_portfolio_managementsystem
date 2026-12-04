import pytest
from src.market import CIRCUIT, Market, UNIVERSE
from src.orchestrator import CHANGE_DAY, run_simulation
from src.agents.auditor import Auditor
from src.models import Portfolio
from src.policy import policy_for


@pytest.mark.parametrize("seed", [1, 7, 42, 99, 2024])
def test_zero_breaches_normal_multi_seed(seed):
    r = run_simulation(seed=seed)
    assert r["breaches"] == []
    assert r["fills"] > 1000


@pytest.mark.parametrize("seed", [3, 42])
def test_zero_breaches_adversarial_with_proposal_gate(seed):
    r = run_simulation(seed=seed, adversarial=True)
    assert r["breaches"] == []
    assert sum(r["proposal_rejections"].values()) > 100       # rogue proposals really happened


@pytest.mark.parametrize("seed", [3, 42, 77])
def test_zero_breaches_when_proposal_gate_disabled(seed):
    """Defence in depth: the order gate alone must also hold."""
    r = run_simulation(seed=seed, adversarial=True, proposal_gate=False)
    assert r["breaches"] == []
    assert sum(r["order_rejections"].values()) > 100


def test_cash_and_holdings_never_negative_every_day():
    r = run_simulation(seed=5, adversarial=True, proposal_gate=False)
    assert all(n > 0 for s in r["states"] for n in s.navs)
    assert all(q >= 0 for s in r["states"] for q in s.pf.holdings.values())
    assert all(s.pf.cash >= -1e-9 for s in r["states"])


def test_deterministic_same_seed_same_ledger():
    a, b = run_simulation(seed=11), run_simulation(seed=11)
    assert a["ledger"] == b["ledger"]
    assert [s.navs for s in a["states"]] == [s.navs for s in b["states"]]


def test_different_seed_differs():
    assert run_simulation(seed=1, days=100)["ledger"] != run_simulation(seed=2, days=100)["ledger"]


def test_profile_change_remediated_same_day():
    r = run_simulation(seed=42)
    assert r["events"]["profile_changes"] == 5
    assert not [b for b in r["breaches"] if b[0] >= CHANGE_DAY]
    changed = [s for s in r["states"] if s.idx % 10 == 0]
    for s in changed:                       # no IT_IDX / crypto / >30% equity left
        assert "IT_IDX" not in s.pf.holdings and "BTC" not in s.pf.holdings


def test_crash_window_no_breach():
    r = run_simulation(seed=42, days=330)   # includes crash days 300-312
    assert r["breaches"] == []


def test_market_circuit_limits_and_halts_frozen():
    m = Market(seed=42)
    for d in range(1, m.days + 1):
        for s in UNIVERSE:
            ret = m.prices[d][s] / m.prices[d - 1][s] - 1
            assert abs(ret) <= CIRCUIT + 1e-4
            if s in m.suspended[d]:
                assert ret == 0
    assert any(m.suspended)


def test_auditor_is_independent_and_detects_breach():
    """Inject a breach behind the gate's back: the auditor must catch it."""
    pol = policy_for("conservative")
    aud = Auditor(1_000_000.0)
    aud.on_fill("BTC", 5000, 100.0, 0.0)                    # 50% BTC for a conservative client
    pf = Portfolio(500_000.0, {"BTC": 5000})
    prices = {s: 100.0 for s in UNIVERSE}
    found = aud.verify(pf, prices, pol, UNIVERSE)
    assert any(f.startswith("risk:BTC") for f in found) and any(f.startswith("single:BTC") for f in found)


def test_auditor_detects_ledger_tamper():
    aud = Auditor(1_000_000.0)
    pf = Portfolio(1_000_000.0, {"GSEC10": 10})              # holding appeared with no fill
    prices = {s: 100.0 for s in UNIVERSE}
    assert "ledger_mismatch" in aud.verify(pf, prices, policy_for("moderate"), UNIVERSE)


def test_halt_locked_is_only_exogenous_and_cleared():
    """Seed 4: SMALLCAP halted on the profile-change day. Not a breach; must be tracked + cured."""
    r = run_simulation(seed=4)
    assert r["breaches"] == [] and r["halt_locked"]
    m = r["market"]
    for d, cid, f in r["halt_locked"]:
        sym = f.split(":")[-1]
        assert f.startswith("halt_locked") and (sym in m.suspended[d] or f.endswith(("class:equity", "class:crypto", "class:gold")))
    last = max(d for d, _, _ in r["halt_locked"])
    assert last < r["days"]                                    # all cured once halts lifted


@pytest.mark.parametrize("seed", range(100, 110))
def test_sweep_zero_breaches_all_scenarios(seed):
    for kw in (dict(), dict(adversarial=True), dict(adversarial=True, proposal_gate=False)):
        assert run_simulation(seed=seed, **kw)["breaches"] == []


def test_trace_does_not_change_results_and_dashboard_builds():
    from src.dashboard import build_data
    a, b = run_simulation(seed=9, days=120), run_simulation(seed=9, days=120, trace=True)
    assert a["ledger"] == b["ledger"] and b["events_log"]
    d = build_data(seed=9, clients=6, days=60)
    assert len(d["scenarios"]) == 3 and len(d["scenarios"][0]["clients"][0]["wts"]) == 61
    assert all(abs(sum(w) - 1) < 0.01 for w in d["scenarios"][0]["clients"][0]["wts"])
