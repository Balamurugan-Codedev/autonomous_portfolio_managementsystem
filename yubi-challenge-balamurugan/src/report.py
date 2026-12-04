from __future__ import annotations
import csv, json, math, os, statistics as st

RF = 0.06


def twr(navs, flows):
    return [(navs[i] - flows[i]) / navs[i - 1] - 1 for i in range(1, len(navs))]


def sharpe(r):
    sd = st.pstdev(r)
    return 0.0 if sd == 0 else (st.mean(r) - RF / 252) / sd * math.sqrt(252)


def max_dd(r):
    idx = peak = 1.0; dd = 0.0
    for x in r:
        idx *= 1 + x; peak = max(peak, idx); dd = min(dd, idx / peak - 1)
    return dd


def summarize(res: dict) -> dict:
    mk = res["market"]; S, B, R, D, BR = [], [], [], [], []
    for s in res["states"]:
        r = twr(s.navs, s.flows)
        c0, h0 = s.hold0
        bh = [c0 + sum(q * mk.prices[d][k] for k, q in h0.items()) for d in range(len(s.navs))]
        rb = [bh[i] / bh[i - 1] - 1 for i in range(1, len(bh))]
        S.append(sharpe(r)); B.append(sharpe(rb)); D.append(max_dd(r)); BR.append(max_dd(rb))
        R.append(math.prod(1 + x for x in r) - 1)
    return dict(scenario=("adversarial" if res["adversarial"] else "normal") +
                ("" if res["proposal_gate"] else "/order-gate-only"),
                clients=res["clients"], days=res["days"], breaches=len(res["breaches"]), halt_locked_client_days=len(res["halt_locked"]),
                fills=res["fills"], order_rejections=res["order_rejections"],
                proposal_rejections=res["proposal_rejections"], events=res["events"],
                mean_sharpe=round(st.mean(S), 2), baseline_sharpe=round(st.mean(B), 2),
                mean_max_drawdown=round(st.mean(D), 4), baseline_max_drawdown=round(st.mean(BR), 4),
                mean_total_return=round(st.mean(R), 4))


def write(res: dict, summary: dict, out: str):
    os.makedirs(out, exist_ok=True)
    tag = summary["scenario"].replace("/", "_")
    with open(os.path.join(out, f"ledger_{tag}.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["day", "client", "symbol", "qty", "price", "fee"]); w.writerows(res["ledger"])
    with open(os.path.join(out, f"report_{tag}.json"), "w") as f:
        json.dump(summary, f, indent=2)
