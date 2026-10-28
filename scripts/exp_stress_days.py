"""Event-day stress test of the surrogate (EXPLORATORY, evaluation only; protocol in results/stress_days/PREREG.md, written before this ran).

    python3 scripts/exp_stress_days.py        # results/stress_days/{per_day.csv, summary.json, README.md}

For each event day and 20 seeded ordinary days: the day's real chain priced at that day's calibrated parameters (walk-forward 'dh' fits) by the EXACT pricer
(CPU, days spread over all cores) and by the final surrogate (hybrid 400k + EMA, seeds 0-2, price-space ensemble) and, for comparison, the differential ANN 400k (seeds 0-2).
Error = |implied vol from surrogate price - implied vol from exact price| in vol points, same price mask as every validation table."""
import datetime as dt
import json
import os
import pickle
import sys
from pathlib import Path

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_k] = "1"
import numpy as np
import pandas as pd
import torch
from joblib import Parallel, delayed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
torch.set_num_threads(1)
from dh2 import data as DD  # noqa: E402
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402
from exp_ensemble import Ensemble  # noqa: E402

OUT = ROOT / "results" / "stress_days"
CK = ROOT / "results" / "pinn2" / "checkpoints"
EVENTS = {"2016-11-09": "demonetisation", "2019-07-05": "budget", "2019-09-20": "tax-cut rally", "2020-02-01": "budget (Saturday session)", "2020-03-12": "COVID crash",
          "2020-03-13": "COVID crash", "2020-03-16": "COVID crash", "2020-03-23": "COVID crash", "2021-02-01": "budget", "2022-02-24": "war", "2024-06-04": "election result"}
SEED_ORD, N_ORD = 20261014, 20


def day_set(surf, eta, state):
    """The 'real set' of one day (same construction as dh2.pinn.validate._real_set): every quote at the day's calibrated parameters, exact prices."""
    P = D._project_pricer()
    th = D.eta_to_theta(eta); v1, v2 = state
    args = D.theta_to_pricer(th, v1, v2)
    rows = {k: [] for k in ("x", "tau", "v1", "v2", "kdf", "u", "exp", "spot")}
    th_rows = []
    for e in range(len(surf.T)):
        q = np.flatnonzero(surf.e == e)
        if not q.size:
            continue
        K = surf.K[q]
        call = np.atleast_1d(P.double_heston_price(surf.spot, K, surf.T[e], surf.r, *args, kind="call", q=surf.q[e]))
        kdf = K * np.exp(-surf.r * surf.T[e]); n = q.size
        rows["x"].append(np.log(surf.F[e] / K)); rows["tau"].append(np.full(n, surf.T[e])); rows["v1"].append(np.full(n, v1)); rows["v2"].append(np.full(n, v2))
        rows["kdf"].append(kdf); rows["u"].append(call / kdf); rows["exp"].append(np.full(n, e)); rows["spot"].append(np.full(n, surf.spot))
        th_rows.append(np.tile(th, (n, 1)))
    out = {k: np.concatenate(v) for k, v in rows.items()}
    out["theta"] = np.concatenate(th_rows)
    return V._finish_labels(out)


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg); EF.set_domain(dom)
    recs = pickle.load(open(D.WALK, "rb"))
    fit = {r["day"].isoformat(): r for r in recs}
    surfs = {s.day.isoformat(): s for s in DD.load_all()}
    train_days, ho_days, test_days = set(dom["train_days"]), set(dom["ho_days"]), set(dom["test_days"])

    days, dropped = [], []
    for d, lab in EVENTS.items():
        if d not in fit:
            dropped.append((d, lab, "no calibrated fit (the walk-forward fits start 2016-12-02)"))
        elif d not in surfs:
            dropped.append((d, lab, "no chain in the data"))
        else:
            days.append((d, "event", lab))
    ev_dates = [dt.date.fromisoformat(d) for d in EVENTS]
    pool = [d for d in sorted(fit) if d in surfs and all(abs((dt.date.fromisoformat(d) - e).days) > 3 for e in ev_dates)]
    rng = np.random.default_rng(SEED_ORD)
    for d in sorted(rng.choice(pool, N_ORD, replace=False)):
        days.append((str(d), "ordinary", ""))
    print(f"{len(days)} days ({sum(k == 'event' for _, k, _ in days)} event, {N_ORD} ordinary); dropped: {dropped}", flush=True)

    def work(item):
        d, kind, lab = item
        r = fit[d]
        return d, kind, lab, day_set(surfs[d], r["eta"], r["state"])
    sets = Parallel(n_jobs=-1, verbose=0)(delayed(work)(it) for it in days)

    models = {"hybrid 400k+EMA (3-seed ensemble)": Ensemble([load_surrogate(CK / f"m1longema400k_hybrid_r3_s{s}.pt", "cpu") for s in (0, 1, 2)]),
              "differential ANN 400k (3-seed ensemble)": Ensemble([load_surrogate(CK / f"m1long400k_dann_r3_s{s}.pt", "cpu") for s in (0, 1, 2)])}
    rows, pooled = [], {m: {"event": [], "ordinary": []} for m in models}
    for d, kind, lab, ref in sets:
        r = fit[d]; th = D.eta_to_theta(r["eta"])
        inbox = bool(D.in_domain(dom, r["eta"], r["state"])[0]); s2 = float(th[6])
        m = V._mask(ref)
        row = {"day": d, "kind": kind, "label": lab, "split": "training days" if d in train_days else "held-out development" if d in ho_days else "test" if d in test_days else "other",
               "n_quotes": int(m.sum()), "sigma2": s2, "in_box": inbox, "sigma2_in_1.0_2.5": bool(1.0 <= s2 <= 2.5)}
        for name, sur in models.items():
            err = 100.0 * (D.implied_vol_unit(np.maximum(D.exact_otm(V.predict_set(sur, ref), ref["x"]), 1e-14), ref["x"], ref["tau"]) - ref["iv"])
            e = np.abs(err[m]); e = e[np.isfinite(e)]
            tag = name.split(" ")[0]
            row[f"{tag}_mean"] = float(e.mean()); row[f"{tag}_p95"] = float(np.percentile(e, 95)); row[f"{tag}_max"] = float(e.max())
            pooled[name][kind].append(e)
        rows.append(row)
        print(f"{d} {kind:8s} {lab:24s} n={row['n_quotes']:4d} sigma2={s2:.2f} box={inbox}  hybrid {row['hybrid_mean']:.4f}  dann {row['differential_mean']:.4f}", flush=True)
    t = pd.DataFrame(rows); t.to_csv(OUT / "per_day.csv", index=False)

    summ = {"dropped": [{"day": a, "label": b, "reason": c} for a, b, c in dropped], "n_days": {k: int((t.kind == k).sum()) for k in ("event", "ordinary")}}
    for name in models:
        tag = name.split(" ")[0]
        ev, od = np.concatenate(pooled[name]["event"]), np.concatenate(pooled[name]["ordinary"])
        te, to = t[t.kind == "event"], t[t.kind == "ordinary"]
        summ[name] = {"event_pooled_mean": float(ev.mean()), "event_pooled_p95": float(np.percentile(ev, 95)), "ordinary_pooled_mean": float(od.mean()), "ordinary_pooled_p95": float(np.percentile(od, 95)),
                      "ratio_event_over_ordinary_pooled_mean": float(ev.mean() / od.mean()), "event_day_mean_of_means": float(te[f"{tag}_mean"].mean()), "ordinary_day_mean_of_means": float(to[f"{tag}_mean"].mean()),
                      "holds_(event pooled mean <= 2x ordinary pooled mean)": bool(ev.mean() <= 2 * od.mean())}
        # same comparison restricted to days inside the validity rule (inside the box AND sigma2 in 1.0-2.5)
        okd = t[t.in_box & t["sigma2_in_1.0_2.5"]]
        ev2 = np.concatenate([pooled[name]["event"][i] for i, (d, k, _) in enumerate([x for x in days if x[1] == "event" and x[0] in set(t.day)]) if d in set(okd.day)] or [np.array([np.nan])])
        od2 = np.concatenate([pooled[name]["ordinary"][i] for i, (d, k, _) in enumerate([x for x in days if x[1] == "ordinary"]) if d in set(okd.day)] or [np.array([np.nan])])
        summ[name]["inside_validity_rule"] = {"event_pooled_mean": float(np.nanmean(ev2)), "ordinary_pooled_mean": float(np.nanmean(od2)), "n_event_days": int(((t.kind == 'event') & t.in_box & t['sigma2_in_1.0_2.5']).sum()), "n_ordinary_days": int(((t.kind == 'ordinary') & t.in_box & t['sigma2_in_1.0_2.5']).sum())}
    summ["share_days_in_box"] = {k: float(t[t.kind == k].in_box.mean()) for k in ("event", "ordinary")}
    summ["share_days_sigma2_in_1.0_2.5"] = {k: float(t[t.kind == k]["sigma2_in_1.0_2.5"].mean()) for k in ("event", "ordinary")}
    summ["splits"] = {k: t[t.kind == k].split.value_counts().to_dict() for k in ("event", "ordinary")}
    json.dump(summ, open(OUT / "summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1)[:3500])
