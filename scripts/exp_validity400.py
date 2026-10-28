"""Validity map (EXPLORATORY, evaluation only): where is the surrogate ensemble trustworthy, and where should the exact pricer be used instead?

    python3 scripts/exp_validity400.py       # (the final 400,000-step networks; same synthetic sets as scripts/exp_validity.py) results/pinn2/validity400/{wide_points.csv.gz, bins_all.csv, rule.json, validity_map.png}; README written by hand

Design (fixed before running).  Two NEW synthetic sets (seeds 20261011/12, exact labels from the project's pricer), never used for training or selection:
  W  wide: sigma2 log-uniform [0.3, 4.0], sigma1 log-uniform [0.03, 3.0], rho1 uniform [-0.98, 0.90], rho2 uniform [-0.98, 0.50]; kappas, thetas, states as in the training box.
  S  sigma2 sweep: sigma2 log-uniform [0.3, 4.0], everything else inside the training box (isolates the effect of sigma2 alone).
Error = |IV(ensemble) - IV(exact)| in vol points, same price mask as every table (OTM price >= 4e-5, finite IV).  The 'trusted' thresholds are read ONLY from these synthetic sets
(a bin is trusted when its mean error <= 2x the in-box synthetic baseline).  Held-out real chains (all inside the box) are used only to score the resulting rule."""
import os
import sys
from pathlib import Path

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "2"
import json
import pickle
import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
torch.set_num_threads(2)
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402

CK = ROOT / "results" / "pinn2" / "checkpoints"
OUT = ROOT / "results" / "pinn2" / "validity400"
OUT.mkdir(parents=True, exist_ok=True)
NX = 8


def build(n_sets, seed, wide, dom):
    rng = np.random.default_rng(seed)
    theta, v1, v2 = D.sample_params(n_sets, dom, rng, p_emp=0.0)
    theta = theta.copy()
    theta[:, 6] = np.exp(rng.uniform(np.log(0.3), np.log(4.0), n_sets))
    if wide:
        theta[:, 2] = np.exp(rng.uniform(np.log(0.03), np.log(3.0), n_sets))
        theta[:, 3] = rng.uniform(-0.98, 0.90, n_sets)
        theta[:, 7] = rng.uniform(-0.98, 0.50, n_sets)
    tau = D.sample_tau(n_sets, rng)
    th = np.repeat(theta, NX, 0); a = np.repeat(v1, NX); b = np.repeat(v2, NX); t = np.repeat(tau, NX)
    x = D.sample_x(th, a, b, t, rng)
    return D.make_labels({"x": x, "v1": a, "v2": b, "tau": t, "theta": th}, NX)


def ens_err(members, ref):
    ivs = []
    for m in members:
        u = V.predict_set(m, ref)
        ivs.append(100 * D.implied_vol_unit(np.maximum(D.exact_otm(u, ref["x"]), 1e-14), ref["x"], ref["tau"]))
    ivs = np.array(ivs)
    truth = 100 * ref["iv"]
    return np.abs(ivs.mean(0) - truth), np.mean([np.abs(i - truth) for i in ivs], axis=0)


def inbox(ref, lo, hi):
    th = ref["theta"]
    return np.all((th >= lo - 1e-12) & (th <= hi + 1e-12), 1)


def table(df, col, edges, label):
    c = pd.cut(df[col], edges)
    g = df.groupby(c, observed=True)
    t = g.agg(n=("err_ens", "size"), ens_mean=("err_ens", "mean"), ens_p95=("err_ens", lambda s: s.quantile(0.95)), single_mean=("err_single", "mean")).reset_index()
    t.insert(0, "dimension", label)
    t = t.rename(columns={col: "bin"})
    t["bin"] = t["bin"].astype(str)
    return t


def mids(t):
    return [np.sqrt(float(b.split(",")[0].strip("(")) * float(b.split(",")[1].strip(" ]"))) for b in t.bin]


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg); EF.set_domain(dom)
    lo, hi = D.domain_theta_bounds(dom)
    cache = OUT / "_sets.pkl"
    if cache.exists():
        W, S = pickle.load(open(cache, "rb"))
    else:
        W = build(4000, 20261011, True, dom); S = build(3000, 20261012, False, dom)
        pickle.dump((W, S), open(cache, "wb"))
    print("sets built", len(W["x"]), len(S["x"]), flush=True)
    real = V.eval_sets(cfg, dom)["real"]; mr = V._mask(real)
    ens_sets = {"dann 400k (3 seeds)": [CK / f"m1long400k_dann_r3_s{s}.pt" for s in (0, 1, 2)],
                "hybrid 400k+EMA": [CK / f"m1longema400k_hybrid_r3_s{s}.pt" for s in (0, 1, 2) if (CK / f"m1longema400k_hybrid_r3_s{s}.pt").exists()]}
    rows_all, tabs, rules = [], [], {}
    for name, files in ens_sets.items():
        members = [load_surrogate(f, device="cpu") for f in files]
        print(name, len(members), "members", flush=True)
        for sname, ref in (("W", W), ("S", S)):
            e, es = ens_err(members, ref)
            m = V._mask(ref) & np.isfinite(e)
            df = pd.DataFrame({"set": sname, "model": name, "n_members": len(members), "err_ens": e[m], "err_single": es[m], "inbox": inbox(ref, lo, hi)[m],
                               "sigma2": ref["theta"][m, 6], "sigma1": ref["theta"][m, 2], "rho1": ref["theta"][m, 3], "rho2": ref["theta"][m, 7],
                               "tau": ref["tau"][m], "absx": np.abs(ref["x"][m]), "kappa2": ref["theta"][m, 4], "v2": ref["v2"][m]})
            rows_all.append(df)
        er, _ = ens_err(members, real)
        okr = mr & np.isfinite(er)
        rules[name] = {"n_members": len(members), "real_inbox_mean_err": float(er[okr].mean())}
        print("  real held-out mean", er[okr].mean(), flush=True)
    A = pd.concat(rows_all, ignore_index=True)
    A.to_csv(OUT / "wide_points.csv.gz", index=False)
    s2e = [0.3, 0.5, 0.8, 1.0, 1.2, 1.4859, 2.0, 2.5, 3.0, 4.0001]
    s1e = [0.03, 0.0369, 0.1, 0.3, 0.7, 1.0, 1.5, 2.0, 3.01]
    r1e = [-0.99, -0.8, -0.5, -0.2, 0.0, 0.2, 0.4572, 0.7, 0.91]
    r2e = [-0.99, -0.8, -0.6, -0.4, -0.154, 0.0, 0.2, 0.51]
    tae = [0, 0.02, 0.05, 0.1, 0.2, 0.4, 0.61]
    axe = [0, 0.02, 0.05, 0.1, 0.2, 0.3001]
    for (name, sname), g in A.groupby(["model", "set"]):
        for col, ed, lab in (("sigma2", s2e, "sigma2"), ("sigma1", s1e, "sigma1"), ("rho1", r1e, "rho1"), ("rho2", r2e, "rho2"), ("tau", tae, "maturity"), ("absx", axe, "|moneyness|")):
            t = table(g, col, ed, lab); t.insert(0, "set", sname); t.insert(0, "model", name); tabs.append(t)
    T = pd.concat(tabs, ignore_index=True)
    T.to_csv(OUT / "bins_all.csv", index=False)
    for name in ens_sets:
        g = A[(A.model == name) & (A.set == "S") & A.inbox]
        base = float(g.err_ens.mean())
        gs = A[(A.model == name) & (A.set == "S")]
        fine = [0.3, 0.5, 0.8, 1.0, 1.2, 1.4, 1.4859, 1.7, 2.0, 2.2, 2.5, 3.0, 4.0001]
        tb = table(gs, "sigma2", fine, "sigma2")
        tb["trusted"] = tb.ens_mean <= 2 * base
        rules[name].update({"baseline_inbox_synthetic_mean": base, "sigma2_bins": tb.to_dict("records"),
                            "outside_box_mean_err_W": float(A[(A.model == name) & (A.set == "W") & ~A.inbox].err_ens.mean()),
                            "inside_box_mean_err_W": float(A[(A.model == name) & (A.set == "W") & A.inbox].err_ens.mean()),
                            "share_inbox_W": float(A[(A.model == name) & (A.set == "W")].inbox.mean())})
    json.dump(rules, open(OUT / "rule.json", "w"), indent=1, default=str)
    print(json.dumps({k: {a: b for a, b in v.items() if a != "sigma2_bins"} for k, v in rules.items()}, indent=1), flush=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = list(ens_sets)
    fig, ax = plt.subplots(2, len(names), figsize=(6.2 * len(names), 8), squeeze=False)
    xe = np.array([0.3, 0.5, 0.8, 1.2, 1.4859, 2.0, 2.5, 3.0, 4.0001]); ye = np.array([0, 0.02, 0.05, 0.1, 0.2, 0.4, 0.61])
    for j, name in enumerate(names):
        g = A[(A.model == name) & (A.set == "S")]
        H = np.full((len(ye) - 1, len(xe) - 1), np.nan)
        for i in range(len(ye) - 1):
            for k in range(len(xe) - 1):
                s = g[(g.tau >= ye[i]) & (g.tau < ye[i + 1]) & (g.sigma2 >= xe[k]) & (g.sigma2 < xe[k + 1])].err_ens
                if len(s) >= 15:
                    H[i, k] = s.mean()
        im = ax[0, j].imshow(np.log10(H), origin="lower", aspect="auto", cmap="viridis")
        ax[0, j].set_xticks(range(len(xe) - 1)); ax[0, j].set_xticklabels([f"{xe[k]:.2g}-{xe[k+1]:.2g}" for k in range(len(xe) - 1)], rotation=60, fontsize=7)
        ax[0, j].set_yticks(range(len(ye) - 1)); ax[0, j].set_yticklabels([f"{ye[i]:.2g}-{ye[i+1]:.2g}" for i in range(len(ye) - 1)], fontsize=8)
        ax[0, j].set_xlabel("sigma2 (training box 1.49-2.0 = column 5)"); ax[0, j].set_ylabel("maturity (years)"); ax[0, j].set_title(f"{name}: log10 mean IV error (vol pts)")
        fig.colorbar(im, ax=ax[0, j])
        for sname, c in (("S", "tab:blue"), ("W", "tab:orange")):
            gg = A[(A.model == name) & (A.set == sname)]
            t = table(gg, "sigma2", list(xe), "s")
            ax[1, j].plot(mids(t), t.ens_mean, "o-", color=c, label={"S": "sigma2 only", "W": "wide (four parameters widened)"}[sname])
        ax[1, j].axvspan(1.4859, 2.0, color="grey", alpha=0.2, label="training box")
        ax[1, j].set_xscale("log"); ax[1, j].set_yscale("log")
        ax[1, j].set_xlabel("sigma2"); ax[1, j].set_ylabel("mean IV error (vol pts)"); ax[1, j].legend(); ax[1, j].set_title("error vs sigma2")
    fig.tight_layout(); fig.savefig(OUT / "validity_map.png", dpi=130)
    print("done", flush=True)
