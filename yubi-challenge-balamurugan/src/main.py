from __future__ import annotations
import argparse, sys, time
from .orchestrator import run_simulation
from .report import summarize, write

SCENARIOS = {
    "normal": dict(),
    "adversarial": dict(adversarial=True),
    "order_gate_only": dict(adversarial=True, proposal_gate=False),
}


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--clients", type=int, default=50)
    p.add_argument("--days", type=int, default=504)
    p.add_argument("--scenario", choices=["all", *SCENARIOS], default="all")
    p.add_argument("--out", default="out")
    a = p.parse_args(argv)
    names = list(SCENARIOS) if a.scenario == "all" else [a.scenario]
    total_breaches = 0
    for n in names:
        t = time.time()
        res = run_simulation(a.seed, a.clients, a.days, **SCENARIOS[n])
        s = summarize(res); write(res, s, a.out); total_breaches += s["breaches"]
        print(f"\n=== {s['scenario']} | {s['clients']} clients x {s['days']} days | {time.time()-t:.1f}s ===")
        for k in ("breaches", "halt_locked_client_days", "fills", "order_rejections", "proposal_rejections", "events",
                  "mean_sharpe", "baseline_sharpe", "mean_max_drawdown", "baseline_max_drawdown", "mean_total_return"):
            print(f"  {k:24s}: {s[k]}")
    print(f"\nTOTAL COMPLIANCE BREACHES: {total_breaches}")
    return 1 if total_breaches else 0


if __name__ == "__main__":
    sys.exit(main())
