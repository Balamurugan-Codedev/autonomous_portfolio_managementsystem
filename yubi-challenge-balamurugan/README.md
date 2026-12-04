# Yubi Challenge — Problem 5: Autonomous Portfolio Management System

Multi-agent portfolio manager for 50 client accounts over a simulated 2-year (504 trading-day) horizon,
with **zero compliance breaches** enforced by a deterministic gate that no agent can bypass.

## Run (one command, ~3 s)
```
make run            # or: docker build -t yubi-p5 . && docker run --rm yubi-p5
make test           # 53 tests: unit, edge-case, fuzz, invariant (~25 s)
```
Python 3.12, stdlib only at runtime; `pytest==8.3.3` (+ pinned transitive deps) for tests. Seeded, fully deterministic.
**Visual replay (browser dashboard):** `python -m src.dashboard` (or `make ui`) writes `out/dashboard.html` (offline, no server) and opens it: pick a scenario and a client, press Play, and watch NAV, allocation vs hard limits, and every approved/rejected/forced trade day by day.

`make run` runs three scenarios and exits non-zero on any breach. Ledgers/reports are written to `out/`.

## Execution flow (per client, per day)
```
Strategy agent ──target weights──► Proposal gate (check_target) ─reject─► fall back to safe target
                                         │ ok
                                         ▼
                               Rebalancer (sells first, integer qty)
                                         ▼
                    Order gate (check_order) ──reject──► logged, portfolio untouched (atomic)
                                         │ ok
                                         ▼
                           Executor (only code that mutates state) ──fills──► Independent Auditor
                                         ▼
                  still in breach? ► compliance.remediation_orders (forced, agent-independent)
```
| Module | Role |
|---|---|
| `src/market.py` | Seeded one-factor simulator, ±8% circuit limits, crash window (day 300-312), trading halts |
| `src/policy.py` | Suitability policies: risk level, single-asset cap, class caps, min cash, per-client bans |
| `src/compliance.py` | Pure gate: `violation`, `check_order`, `check_target`, `needs_attention`, `remediation_orders` |
| `src/agents/` | `strategy` (momentum-tilted, regime de-risk), `rebalancer`, `auditor` (shadow-ledger replay), rogue test agent |
| `src/orchestrator.py` | Daily loop, events (deposits day 120, risk-profile downgrade + new ban day 252) |

## Scenarios
1. **normal** — honest strategy.  2. **adversarial** — 30% of proposals are illegal (leverage, shorts, banned, concentrated).
3. **order_gate_only** — proposal gate disabled; the order gate + forced remediation alone must hold.
