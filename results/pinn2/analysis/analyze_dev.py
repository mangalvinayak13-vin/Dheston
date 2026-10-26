"""Error breakdown by regime on the DEVELOPMENT 'mix' set (24,000 in-distribution points), the set the protocol allows for choosing fixes.
Repeats the held-out breakdown of analyze.py (which looked at the 'real' set and so can only suggest hypotheses).  CPU only, one thread.
Output: results/pinn2/analysis/breakdown_dev.csv and a console table."""
import os
import sys
from pathlib import Path

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
ROOT = Path("/Users/vinayakmangal/Everything related to my projects/Dheston")
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import numpy as np
import pandas as pd
import torch

torch.set_num_threads(1)
from dh2.pinn import data as D
from dh2.pinn import train as TR
from dh2.pinn import validate as V
from dh2.pinn2 import evalfull as EF
from dh2.pinn2.model2 import load_surrogate

OUT = ROOT / "results/pinn2/analysis"
CK = ROOT / "results/pinn2/checkpoints"
cfg = TR.load_cfg(); dom = TR.get_domain(cfg); EF.set_domain(dom)
mix = V.eval_sets(cfg, dom)["mix"]
m = V._mask(mix)
print("mix keys:", sorted(mix), "| scored:", int(m.sum()))
names = ["m1_hybrid_r3", "m1_dann_r3", "m1_ann_r3", "m1_pinn_new_r3"]
th = mix["theta"]
df = pd.DataFrame({"x": mix["x"], "tau": mix["tau"], "v1": mix["v1"], "v2": mix["v2"], "sig1": th[:, 2], "sig2": th[:, 6], "rho1": th[:, 3], "rho2": th[:, 7], "kappa1": th[:, 0]})[m].reset_index(drop=True)
for n in names:
    e = np.zeros(len(mix["x"]))
    errs = []
    for s in (0, 1, 2):
        sur = load_surrogate(CK / f"{n}_s{s}.pt", "cpu")
        u = V.predict_set(sur, mix)
        iv = D.implied_vol_unit(np.maximum(D.exact_otm(u, mix["x"]), 1e-14), mix["x"], mix["tau"])
        errs.append(np.abs(100 * (iv - mix["iv"])))
    df["e_" + n] = np.mean(errs, axis=0)[m]            # mean over the 3 seeds of the absolute error per point
    print(n, "dev mean abs IV error (3-seed mean):", round(float(df["e_" + n].mean()), 4), flush=True)
q = lambda s, b: pd.qcut(s, b, duplicates="drop")
buckets = {"tau_days": pd.cut(df.tau * 365, [0, 7, 14, 30, 60, 120, 220]), "x": pd.cut(df.x, [-1, -0.15, -0.08, -0.03, 0, 0.03, 0.08, 0.15, 1]),
           "sigma1": q(df.sig1, 4), "rho1": q(df.rho1, 4), "rho2": q(df.rho2, 4), "kappa1": q(df.kappa1, 4), "v1": q(df.v1, 4), "v2": q(df.v2, 4)}
rows = []
for bn, b in buckets.items():
    for lab, g in df.groupby(b, observed=True):
        r = {"dim": bn, "bucket": str(lab), "n": len(g)}
        for n in names:
            r[n + "_mean"] = g["e_" + n].mean(); r[n + "_share"] = g["e_" + n].sum() / df["e_" + n].sum()
        r["hyb_minus_dann"] = r["m1_hybrid_r3_mean"] - r["m1_dann_r3_mean"]
        rows.append(r)
T = pd.DataFrame(rows)
T.to_csv(OUT / "breakdown_dev.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(T[["dim", "bucket", "n", "m1_hybrid_r3_mean", "m1_dann_r3_mean", "m1_ann_r3_mean", "m1_pinn_new_r3_mean", "m1_hybrid_r3_share", "hyb_minus_dann"]].round(3).to_string())
