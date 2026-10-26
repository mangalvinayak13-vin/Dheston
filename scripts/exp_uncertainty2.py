"""Sureness checker v2 (EXPLORATORY): a 'difficulty predictor' fitted on the DEVELOPMENT set only and scored on the held-out real chains.

    python3 scripts/exp_uncertainty2.py       # results/pinn2/uncertainty/{v2_summary.csv, v2_gating.csv}

Idea: the surrogate's error depends on where the quote is (wings, long maturities, vol-of-vol, correlations), so a small model that predicts the error from the quote's inputs - optionally together with the
three-seed disagreement - may flag unreliable answers better than disagreement alone (v1: Spearman 0.13 to 0.22, barely better than random gating).
Design (fixed before running): per method with three seeds, the ensemble's absolute IV error is computed on (a) the development 'mix' set and (b) the held-out real set. A HistGradientBoostingRegressor
(default settings, no tuning) is fitted on the development points only, target log(error + 1e-4), features = x, tau, |x|/sqrt(total variance), log OTM price, the 8 model parameters, v1, v2 [+ seed spread in variant B].
It then predicts a difficulty for every held-out quote; we report the Spearman correlation with the real error, the error by predicted-difficulty quartile, and the gating curve
(the most 'difficult' q% priced by the exact pricer, error 0) versus random gating (a q% cut) and versus v1 (seed disagreement alone).  The held-out set is used only to score.
Sureness score for display = 100 x (1 - percentile rank of predicted difficulty among development points)."""
import os
import sys
from pathlib import Path

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "2"
import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
torch.set_num_threads(1)
from scipy.stats import spearmanr  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402

from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402

CK = ROOT / "results" / "pinn2" / "checkpoints"
OUT = ROOT / "results" / "pinn2" / "uncertainty"
OUT.mkdir(parents=True, exist_ok=True)
SETS = [("dann_r3 30k", "m1_dann_r3"), ("hybrid_r3 30k+EMA", "m1ema_hybrid_r3"), ("dann_r3 100k", "m1long_dann_r3"), ("dann_r3 200k", "m1long200k_dann_r3")]


def ens_errors(prefix, ref, m):
    ivs = []
    for s in (0, 1, 2):
        sur = load_surrogate(CK / f"{prefix}_s{s}.pt", "cpu")
        u = V.predict_set(sur, ref)
        ivs.append(100 * D.implied_vol_unit(np.maximum(D.exact_otm(u, ref["x"]), 1e-14), ref["x"], ref["tau"]))
    ivs = np.array(ivs)[:, m]
    truth = 100 * ref["iv"][m]
    return np.abs(ivs.mean(0) - truth), ivs.std(0, ddof=1)


def features(ref, m, spread=None):
    th = ref["theta"][m]
    w = D.total_variance(th, ref["v1"][m], ref["v2"][m], ref["tau"][m])
    cols = {"x": ref["x"][m], "tau": ref["tau"][m], "x_over_sd": np.abs(ref["x"][m]) / np.sqrt(np.maximum(w, 1e-10)), "log_otm": np.log(np.maximum(ref["u_otm"][m], 1e-12)),
            "v1": ref["v1"][m], "v2": ref["v2"][m]}
    for i, n in enumerate(D.THETA_NAMES):
        cols[n] = th[:, i]
    if spread is not None:
        cols["seed_spread"] = spread
    return pd.DataFrame(cols)


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg); EF.set_domain(dom)
    sets = V.eval_sets(cfg, dom)
    real, mix = sets["real"], sets["mix"]
    mr, mm = V._mask(real), V._mask(mix)
    rows, grows = [], []
    for label, prefix in SETS:
        if not all((CK / f"{prefix}_s{s}.pt").exists() for s in (0, 1, 2)):
            print("skip", label); continue
        er, sr = ens_errors(prefix, real, mr)
        ed, sd = ens_errors(prefix, mix, mm)
        okr, okd = np.isfinite(er) & np.isfinite(sr), np.isfinite(ed) & np.isfinite(sd)
        out = {"method": label, "ensemble_error_real": float(er[okr].mean()), "spearman_seed_spread_only": float(spearmanr(sr[okr], er[okr])[0])}
        for variant, use_spread in (("A_features", False), ("B_features+spread", True)):
            Xd = features(mix, mm, sd if use_spread else None)[okd]
            Xr = features(real, mr, sr if use_spread else None)[okr]
            gb = HistGradientBoostingRegressor(random_state=0).fit(Xd, np.log(ed[okd] + 1e-4))
            pr = gb.predict(Xr)
            out[f"spearman_{variant}"] = float(spearmanr(pr, er[okr])[0])
            qr = pd.qcut(pr, 4, labels=False, duplicates="drop")
            qm = [float(er[okr][qr == i].mean()) for i in sorted(set(qr))]
            out[f"error_q1_{variant}"], out[f"error_q4_{variant}"] = qm[0], qm[-1]
            order = np.argsort(-pr)
            for qq in (0.05, 0.10, 0.20):
                k = int(qq * okr.sum()); kept = np.ones(okr.sum(), bool); kept[order[:k]] = False
                grows.append({"method": label, "variant": variant, "exact_share": qq, "mean_error": float(er[okr][kept].sum() / okr.sum()), "random_gating_error": float(er[okr].mean() * (1 - qq))})
        order = np.argsort(-sr[okr])
        for qq in (0.05, 0.10, 0.20):
            k = int(qq * okr.sum()); kept = np.ones(okr.sum(), bool); kept[order[:k]] = False
            grows.append({"method": label, "variant": "v1_seed_spread_only", "exact_share": qq, "mean_error": float(er[okr][kept].sum() / okr.sum()), "random_gating_error": float(er[okr].mean() * (1 - qq))})
        rows.append(out)
        print(f"{label:20s} spearman: seed-spread {out['spearman_seed_spread_only']:+.2f} | features {out['spearman_A_features']:+.2f} | features+spread {out['spearman_B_features+spread']:+.2f}", flush=True)
    pd.DataFrame(rows).to_csv(OUT / "v2_summary.csv", index=False)
    pd.DataFrame(grows).to_csv(OUT / "v2_gating.csv", index=False)
