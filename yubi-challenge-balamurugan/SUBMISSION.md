# Problem 5 – Autonomous Portfolio Management System
**Candidate Name:** V. Balamurugan
**Institution & Roll Identifier:** [College Name] | 2023503015
**GitHub Repository Link:** [https://github.com/Balamurugan-Codedev/autonomous_portfolio_managementsystem/tree/main/yubi-challenge-balamurugan]
**Target Commit Hash:** [6543df0a6e5d909ffc057b3eedb2f8f2e648efa6] 

## 1. Problem Definition
Run continuous asset management for 50 clients over a simulated two years with zero compliance breaches or unsuitable trades. Agents are fallible, so safety must not depend on agent correctness.

## 2. Solution Approach with usecase
1. Each client has a risk profile (conservative/moderate/aggressive), per-client bans, and hard limits.
2. A strategy agent proposes target weights daily (monthly staggered, or when near a limit).
3. A compliance gate vets the proposal, then every order; only approved orders execute.
4. An independent auditor replays fills and re-checks all limits each day.
5. Use case: a client downgrades risk and bans IT_IDX mid-horizon; the system liquidates unsuitable holdings the same day.

**Trade-offs:** rule-based agents over LLM agents (deterministic, defensible, reproducible); two gate layers (proposal + order) for defence in depth; targets held at 75% of limits so drift cannot breach between checks.

## 3. User Interface Design
CLI summary plus CSV ledgers/JSON in `out/`. `python -m src.dashboard` builds an offline HTML replay: scenario tabs, client selector, day slider/Play, NAV and allocation charts, allocation bars against red hard-limit ticks, and a colour-coded feed of fills, gate rejections and forced liquidations.

## 4. System Architecture & Technical Approach
**Formulation:** violation(P) = Σ excess weight over single caps + class caps + min-cash shortfall + full weight of banned/over-risk holdings. Compliant ⇔ violation = 0.
**Order rule:** buy approved iff post-violation = 0 or strictly lower; sell approved iff it does not worsen violation (remediation always possible). Structural rules: no shorts, no negative cash (fees included), no halted/unknown assets.
**Choices:** immutable dataclasses and pure functions (gate is replayable and trivially testable); integer share quantities; stdlib only (zero dependency risk); seeded RNG for determinism. Gate cost is ~10 µs/order.

## 5. Invariants, Concurrency & Edge Conditions
**Invariants:** (I1) zero end-of-day breaches; (I2) cash ≥ 0 and holdings ≥ 0 always; (I3) rejected order leaves the portfolio object unchanged (atomic); (I4) gate never worsens violation (fuzzed, 16,000 random orders over 4 policies); (I5) same seed ⇒ identical ledger; (I6) auditor shadow ledger equals executor state.
**Targeted adversarial tests:** leverage, shorts, banned/over-risk assets, crypto concentration, min-cash squeeze, buy-while-in-breach, 12-day crash with ±8% circuit limits, trading halts, mid-horizon profile downgrade, auditor catching injected breaches and ledger tampering. Per-client state is independent (no shared mutable state), so clients parallelise trivially.

## 6. Empirical Benchmarks & Performance Metrics
Environment: Python 3.12, single core; 10 synthetic assets, 50 clients, 504 days, 10 bps costs, rf 6%.
- **Breaches: 0** across 120 full runs (40 seeds × 3 scenarios) and 10 more in the test sweep.
- Seed 42: 3,067 fills; adversarial run rejected 383 rogue proposals (239 unsuitable, 77 leverage, 67 negative); order-gate-only run rejected 690+436+13 orders, still 0 breaches.
- 40-seed normal mean: Sharpe −0.34 vs −0.45 for buy-and-hold of the day-0 portfolio; max drawdown −15.7% vs −18.2%; mean return +8.1%. Sharpe is negative because the simulated drift is modest, a 12-day crash is included, and rf is 6%; I claim risk reduction, not alpha.
- Runtime: 0.6 s per scenario (50 clients); 5.3 s for 500 clients (linear).
- **Halt-locked:** 44 client-days across 40 seeds where an unsuitable asset was halted on a risk-change day and could not be sold. Reported separately, never counted as compliant, and cured once the halt lifted.

## 7. Trade-Off Analysis & Scalability Limits
Conservative buffers cost return (more cash). Strict gating can block useful trades (one buy near a limit rejected). The simulator is a single-factor model, not real market data. At 10× (500 clients), runtime is ~5 s; at 10,000+ clients the bottlenecks are Python's per-order gate loop and the ledger list in memory. Remediation: shard clients across processes (state is independent), stream the ledger to disk or a queue, and vectorise weight calculations.

## 8. AI Assistance Audit Log
**Tool:** Claude (Anthropic, claude.ai) for scaffolding, tests and drafting.
**Flaw 1:** The AI wrote remediation as one pass of orders computed from the start-of-day state. Seed 3 showed a conservative client end the day with a gold-class breach: fees from earlier sells shifted weights, and a gold sell planned earlier was rejected. Diagnosis: sequential orders invalidate a plan made on stale state. Fix: re-plan up to 4 passes while violation > 0.
**Flaw 2:** The AI assumed the gate alone guarantees compliance. A 40-seed sweep produced 186 breaches: (a) a rogue target could keep unsuitable holdings, so I added agent-independent `remediation_orders`; (b) halted assets cannot be sold, so I added the halt-locked category with explicit reporting rather than hiding it.
