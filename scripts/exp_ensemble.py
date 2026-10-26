"""Seed ensembles (EXPLORATORY, labelled as ensembles everywhere): average the prices of the three seeds' networks of one method and score the average
exactly like a single network (real held-out chains, same mask, same Greeks points), next to the mean of the members scored one by one.

    python3 scripts/exp_ensemble.py              # all methods whose checkpoints exist: 30,000-step finals (m1_<method>_s0..2) and long runs (m1long_<method>_s0..2)

Output: results/pinn2/tables/ensemble.csv.  No tuning is done here; an ensemble of fixed, already-trained members cannot be tuned on the held-out set.
The ensemble costs 3x the evaluation time of a single network; say so whenever it is quoted."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402

CK = ROOT / "results" / "pinn2" / "checkpoints"
OUT = ROOT / "results" / "pinn2" / "tables" / "ensemble.csv"


class Ensemble:
    """Average of several surrogates in price space (and of their Greeks); same inference API as dh2.pinn.surrogate.Surrogate for the scoring code."""

    def __init__(self, members):
        self.members = members
        self.info = {}

    def price_normalized(self, *a, **k):
        return np.mean([m.price_normalized(*a, **k) for m in self.members], axis=0)

    def greeks(self, *a, **k):
        gs = [m.greeks(*a, **k) for m in self.members]
        return {key: np.mean([g[key] for g in gs], axis=0) for key in gs[0]}


def score(sur, sets):
    ev = EF.iv_metrics(sur, sets, ("real",))["real"]
    gr = EF.greek_stats(sur, sets)
    return {"real_mean": ev["mean"], "real_p95": ev["p95"], "gamma_med": gr["gamma_med"], "gamma_p95": gr["gamma_p95"]}


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    EF.set_domain(dom)
    sets = V.eval_sets(cfg, dom)
    rows = []
    for prefix, label in (("m1_", "30k"), ("m1ema_", "30k+EMA"), ("m1long_", "100k"), ("m1long200k_", "200k"), ("m1longema200k_", "200k+EMA"), ("m1long400k_", "400k"), ("m1longema400k_", "400k+EMA")):
        for method in ("ann_r3", "dann_r3", "pinn_new_r3", "hybrid_r3", "hybrid_r5"):
            files = [CK / f"{prefix}{method}_s{s}.pt" for s in (0, 1, 2)]
            if not all(f.exists() for f in files):
                continue
            members = [load_surrogate(f, device="cpu") for f in files]
            singles = [score(m, sets) for m in members]
            ens = score(Ensemble(members), sets)
            row = {"method": method, "steps": label, "n_members": 3}
            for k in ens:
                row[k + "_single_mean"] = float(np.mean([s[k] for s in singles]))
                row[k + "_single_sd"] = float(np.std([s[k] for s in singles], ddof=1))
                row[k + "_ensemble"] = ens[k]
            rows.append(row)
            print(method, label, f"single {row['real_mean_single_mean']:.4f} +- {row['real_mean_single_sd']:.4f}  ensemble {ens['real_mean']:.4f}  | gamma single {row['gamma_med_single_mean']:.4f} ensemble {ens['gamma_med']:.4f}", flush=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
