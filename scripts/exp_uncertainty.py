"""Model-side 'sureness checker' (EXPLORATORY, evaluation only; nothing is tuned): does the disagreement between independently trained seeds tell us where a surrogate is wrong?

    python3 scripts/exp_uncertainty.py        # results/pinn2/uncertainty/{summary.csv, buckets.csv, gating.csv, README.md is written by hand}

For each method with three trained seeds (same recipe, different seeds) the implied vol of every scored real held-out quote is computed by each seed.  Uncertainty = the standard deviation of the three
IVs (vol points).  Error = |mean IV of the three seeds - exact IV| (the 3-seed ensemble's own error).  We report:
  * Spearman correlation between uncertainty and error;
  * the mean error by uncertainty quartile (a useful checker has errors rising with uncertainty);
  * the 'gating' curve: if the most uncertain q% of quotes were priced by the EXACT pricer instead (error 0) and the rest by the ensemble, the mean error versus q (the exact-pricer share q is the cost).
No parameter of the checker is fitted: quartiles and gating use the uncertainty ranking only.  Evaluation set = the held-out real chains (as in every B2 table); it is used only to score.
"""
import os
import sys
from pathlib import Path

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"
import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
torch.set_num_threads(1)
from scipy.stats import spearmanr  # noqa: E402

from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402

CK = ROOT / "results" / "pinn2" / "checkpoints"
OUT = ROOT / "results" / "pinn2" / "uncertainty"
OUT.mkdir(parents=True, exist_ok=True)
SETS = [("ann_r3 30k", "m1_ann_r3"), ("dann_r3 30k", "m1_dann_r3"), ("pinn_new_r3 30k", "m1_pinn_new_r3"), ("hybrid_r3 30k", "m1_hybrid_r3"),
        ("hybrid_r3 30k+EMA", "m1ema_hybrid_r3"), ("dann_r3 100k", "m1long_dann_r3"), ("hybrid_r3 100k", "m1long_hybrid_r3"), ("dann_r3 200k", "m1long200k_dann_r3")]

if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg); EF.set_domain(dom)
    real = V.eval_sets(cfg, dom)["real"]
    m = V._mask(real)
    rows, brows, grows = [], [], []
    for label, prefix in SETS:
        files = [CK / f"{prefix}_s{s}.pt" for s in (0, 1, 2)]
        if not all(f.exists() for f in files):
            print("skip", label, "(checkpoints missing)"); continue
        ivs = []
        for f in files:
            sur = load_surrogate(f, "cpu")
            u = V.predict_set(sur, real)
            ivs.append(100 * D.implied_vol_unit(np.maximum(D.exact_otm(u, real["x"]), 1e-14), real["x"], real["tau"]))
        ivs = np.array(ivs)[:, m]
        truth = 100 * real["iv"][m]
        ens = ivs.mean(0)
        err = np.abs(ens - truth)
        unc = ivs.std(0, ddof=1)
        ok = np.isfinite(err) & np.isfinite(unc)
        err, unc = err[ok], unc[ok]
        rho = spearmanr(unc, err)[0]
        q = pd.qcut(unc, 4, labels=False, duplicates="drop")
        qm = [float(err[q == i].mean()) for i in sorted(set(q))]
        rows.append({"method": label, "n": len(err), "ensemble_mean_error": err.mean(), "spearman_unc_vs_err": rho, "error_q1_lowest_unc": qm[0], "error_q4_highest_unc": qm[-1],
                     "ratio_q4_over_q1": qm[-1] / qm[0], "uncertainty_median": float(np.median(unc))})
        for i, v in enumerate(qm):
            brows.append({"method": label, "unc_quartile": i + 1, "mean_error": v})
        order = np.argsort(-unc)
        for qq in (0, 0.01, 0.02, 0.05, 0.10, 0.20):
            k = int(qq * len(err))
            kept = np.ones(len(err), bool); kept[order[:k]] = False
            grows.append({"method": label, "exact_share": qq, "mean_error": float(err[kept].sum() / len(err)), "p95_error": float(np.percentile(np.where(kept, err, 0.0), 95))})
        print(f"{label:20s} spearman {rho:+.2f} | error by uncertainty quartile " + " ".join(f"{v:.4f}" for v in qm) + f" | ens error {err.mean():.4f}", flush=True)
    pd.DataFrame(rows).to_csv(OUT / "summary.csv", index=False)
    pd.DataFrame(brows).to_csv(OUT / "buckets.csv", index=False)
    pd.DataFrame(grows).to_csv(OUT / "gating.csv", index=False)
