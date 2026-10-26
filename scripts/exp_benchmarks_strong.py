"""Work package F2, part 1: stronger model-free benchmarks for the jump model + misfit (same protocol as scripts/exp_wing_benchmark.py).

    python3 scripts/exp_benchmarks_strong.py svifit [--shard i/n]   # raw-SVI fit of every needed (day, expiry) smile (cached, resumable)
    python3 scripts/exp_benchmarks_strong.py tune                   # choose every setting on the DEVELOPMENT years (2016-2021) only, write frozen_config.json
    python3 scripts/exp_benchmarks_strong.py test                   # score the frozen benchmarks ONCE on the test period (2022-01-03 on), tables and figures

Every benchmark predicts the implied vols of day t+1 from day t (and, for the two dynamic ones, t-1 and t-2) and nothing later. Quotes are read at the
time-scaled strike x = m1 sqrt(T0/T1) of yesterday's matched expiry (as in evalpairs.pred_smile_scaled).
  (a) linear wings: beyond yesterday's quoted range, continue the line through the K outermost quotes, slope multiplied by a damping factor lam.
  (b) SVI continuation: raw SVI (dh2/svi.py) fitted to yesterday's matched smile, read at x ('svi_all': everywhere; 'svi_out': interpolation inside the
      quoted range, SVI outside it). Expiries with fewer than 6 quotes fall back to the chosen linear-wing benchmark.
  (c) level shift estimated from yesterday alone: lc * (roll-down of yesterday's ATM term structure to the expiry's new time left) + phi * (ATM change
      from the day before yesterday to yesterday).
  (d) the benchmark's own out-of-sample residual of day t (its forecast from t-1 against day t's quotes), carried to day t+1 and scaled by psi.
Settings are chosen stage by stage on the development days (lowest mean daily IV RMSE over all quotes), frozen in results/benchmark_strong/frozen_config.json,
and only then is the test period read.  The SVI variant choice uses a subsample of the development days (every 5th day and its predecessor) because an SVI
fit costs 0.3 s per expiry.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import json
import pickle
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from dh2 import evalpairs as EP, svi as SV            # noqa: E402
from dh2.data import load_all                          # noqa: E402
from exp_wing_benchmark import inside_mask, smile_linear_wings   # noqa: E402
from tournament import boot                            # noqa: E402

OUT = HERE / "results" / "benchmark_strong"
SVC = OUT / "_svi_cache"
SPLIT = date(2022, 1, 1)
FLOOR, CAP = 0.02, 3.0
KS = (2, 3, 4, 5, 6)
LAMS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25)
LCS = (0.0, 0.5, 1.0, 1.5)
PHIS = (-0.5, -0.25, 0.0, 0.25, 0.5)
PSIS = (0.0, 0.25, 0.5, 0.75, 1.0)
SUB = 5


# ------------------------------------------------------------------ data
def world():
    S = load_all()
    h = pickle.load(open(HERE / "data" / "results" / "hyb_dhj_main.pkl", "rb"))
    days = sorted(h["carry_res"])
    dev = [t for t in days if S[t].day < SPLIT]
    test = [t for t in days if S[t].day >= SPLIT]
    return S, h, dev, test


def svi_days(S, dev, test):
    need = set(test) | {t - 1 for t in test}
    for t in dev:
        if t % SUB == 0:
            need |= {t, t - 1}
    return sorted(x for x in need if x >= 0)


def fit_task(S, t):
    s, out = S[t], {}
    for e in range(len(s.T)):
        q = np.flatnonzero(s.e == e)
        if q.size < SV.MIN_QUOTES:
            continue
        try:
            out[e] = SV.fit_expiry(np.log(s.K[q] / s.F[e]), s.iv[q], s.T[e])["params"]
        except Exception:
            pass
    return out


def svifit(shard):
    i0, n = shard
    S, h, dev, test = world()
    SVC.mkdir(parents=True, exist_ok=True)
    tasks = svi_days(S, dev, test)
    for pos, t in enumerate(tasks):
        if pos % n != i0 or (SVC / f"d{t}.pkl").exists():
            continue
        p = SVC / f"d{t}.pkl"
        pickle.dump(fit_task(S, t), open(p.with_suffix(".tmp"), "wb"))
        p.with_suffix(".tmp").replace(p)
        if pos % 25 == 0:
            print(f"{pos}/{len(tasks)}", flush=True)


# ------------------------------------------------------------------ benchmark machinery
class Bench:
    def __init__(self, S):
        self.S = S
        self._sl, self._memo, self._svi = {}, {}, {}

    def consecutive(self, t):
        return t >= 0 and (self.S[t + 1].day - self.S[t].day).days <= 5

    def slices(self, t):
        if t in self._sl:
            return self._sl[t]
        S0, S1 = self.S[t], self.S[t + 1]
        m0, m1 = EP._log_m(S0), EP._log_m(S1)
        atm = np.array([S0.atm_iv(e) for e in range(len(S0.T))])
        good = np.isfinite(atm)
        o = np.argsort(S0.T[good])
        Ts, As = S0.T[good][o], atm[good][o]
        out = []
        for e1 in range(len(S1.T)):
            q1 = np.flatnonzero(S1.e == e1)
            e0 = EP._match_expiry(S0, S1, e1)
            q0 = np.flatnonzero(S0.e == e0)
            if q0.size < 2:
                continue
            od = np.argsort(m0[q0])
            xs, ys = m0[q0][od], S0.iv[q0][od]
            x = m1[q1] * np.sqrt(S0.T[e0] / S1.T[e1])
            roll = (np.interp(S1.T[e1], Ts, As) - atm[e0]) if Ts.size >= 2 and np.isfinite(atm[e0]) else 0.0
            mom = 0.0
            if t >= 1 and self.consecutive(t - 1) and np.isfinite(atm[e0]):
                ep = EP._match_expiry(self.S[t - 1], S0, e0)
                a_prev = self.S[t - 1].atm_iv(ep)
                mom = float(atm[e0] - a_prev) if np.isfinite(a_prev) else 0.0
            out.append({"q1": q1, "e0": e0, "xs": xs, "ys": ys, "x": x, "T0": S0.T[e0], "roll": float(roll), "mom": mom})
        self._sl[t] = out
        return out

    def svi_params(self, t):
        if t not in self._svi:
            p = SVC / f"d{t}.pkl"
            self._svi[t] = pickle.load(open(p, "rb")) if p.exists() else None
        return self._svi[t]

    def base(self, t, k, lam, mode="wing"):
        n = self.S[t + 1].n
        out = np.full(n, np.nan)
        sp = self.svi_params(t) if mode != "wing" else None
        if mode != "wing":
            assert sp is not None, f"SVI fits missing for day index {t}"
        for sl in self.slices(t):
            xs, ys, x = sl["xs"], sl["ys"], sl["x"]
            y = np.interp(x, xs, ys)
            lo, hi = x < xs[0], x > xs[-1]
            if mode != "wing" and sl["e0"] in sp:
                w = SV.svi_w(x, sp[sl["e0"]])
                v = np.sqrt(np.maximum(w, 1e-12) / sl["T0"])
                if mode == "svi_all":
                    y = v
                else:
                    y[lo], y[hi] = v[lo], v[hi]
            else:
                kk = min(k, len(xs))
                sl_, sr_ = np.polyfit(xs[:kk], ys[:kk], 1)[0] * lam, np.polyfit(xs[-kk:], ys[-kk:], 1)[0] * lam
                y[lo] = ys[0] + sl_ * (x[lo] - xs[0])
                y[hi] = ys[-1] + sr_ * (x[hi] - xs[-1])
            out[sl["q1"]] = np.clip(y, FLOOR, CAP)
        return out

    def predict(self, t, c, with_resid=True):
        key = (t, c["mode"], c["k"], c["lam"], c["lc"], c["phi"], c["psi"] if with_resid else 0.0)
        if key in self._memo:
            return self._memo[key]
        p = self.base(t, c["k"], c["lam"], c["mode"])
        if c["lc"] or c["phi"]:
            sh = np.zeros(len(p))
            for sl in self.slices(t):
                sh[sl["q1"]] = c["lc"] * sl["roll"] + c["phi"] * sl["mom"]
            p = np.maximum(p + sh, FLOOR)
        if with_resid and c["psi"] and self.consecutive(t - 1):
            r = self.S[t].iv - self.predict(t - 1, c, with_resid=False)
            r = np.nan_to_num(EP.carry_values(self.S[t], self.S[t + 1], np.nan_to_num(r)))
            p = np.maximum(p + c["psi"] * r, FLOOR)
        if len(self._memo) > 4000:
            self._memo.clear()
        self._memo[key] = p
        return p


def cfg(**kw):
    c = {"mode": "wing", "k": 3, "lam": 1.0, "lc": 0.0, "phi": 0.0, "psi": 0.0}
    c.update(kw)
    return c


def daily_rmse(B, c, days, ref):
    """Mean daily IV RMSE (vol points) over the quotes where the reference (edge-value benchmark) exists."""
    v = []
    for t in days:
        S1 = B.S[t + 1]
        p = B.predict(t, c)
        m = np.isfinite(ref[t]) & np.isfinite(S1.iv) & np.isfinite(p)
        v.append(np.sqrt(np.mean((100 * (p[m] - S1.iv[m])) ** 2)))
    return float(np.mean(v)), np.array(v)


def tune():
    S, h, dev, test = world()
    B = Bench(S)
    ref = {t: EP.pred_smile_scaled(S[t], S[t + 1]) for t in dev}
    log = []

    def run(label, c, days, stage):
        m, _ = daily_rmse(B, c, days, ref)
        log.append({"stage": stage, "label": label, **c, "n_days": len(days), "dev_mean_rmse": m})
        return m

    base_edge = float(np.mean([EP.score(ref[t], S[t + 1])["rmse"] for t in dev]))
    log.append({"stage": "ref", "label": "edge-value benchmark", **cfg(), "n_days": len(dev), "dev_mean_rmse": base_edge})
    # (a)
    best = (9e9, None)
    for k in KS:
        for lam in LAMS:
            m = run(f"wing k={k} lam={lam}", cfg(k=k, lam=lam), dev, "a")
            if m < best[0]:
                best = (m, (k, lam))
    ka, la = best[1]
    print(f"(a) best k={ka} lam={la}: dev {best[0]:.4f}; ref (k=3, lam=1) {[r['dev_mean_rmse'] for r in log if r['label']=='wing k=3 lam=1.0'][0]:.4f}", flush=True)
    # (b) on the SVI subsample
    sub = [t for t in dev if t % SUB == 0]
    ma = run("wing (a) on SVI subsample", cfg(k=ka, lam=la), sub, "b")
    ms_all = run("svi_all", cfg(mode="svi_all", k=ka, lam=la), sub, "b")
    ms_out = run("svi_out", cfg(mode="svi_out", k=ka, lam=la), sub, "b")
    opts = {"wing": ma, "svi_all": ms_all, "svi_out": ms_out}
    mode = min(opts, key=opts.get)
    print(f"(b) subsample dev: {opts} -> base = {mode}", flush=True)
    days_c = dev if mode == "wing" else sub
    # (c) level shift, greedily: roll-down first, then momentum
    b0 = dict(mode=mode, k=ka, lam=la)
    lc_best = min(LCS, key=lambda lc: run(f"lc={lc}", cfg(**b0, lc=lc), days_c, "c1"))
    phi_best = min(PHIS, key=lambda ph: run(f"lc={lc_best} phi={ph}", cfg(**b0, lc=lc_best, phi=ph), days_c, "c2"))
    # (d) own residual
    psi_best = min(PSIS, key=lambda ps: run(f"lc={lc_best} phi={phi_best} psi={ps}", cfg(**b0, lc=lc_best, phi=phi_best, psi=ps), days_c, "d"))
    # (d) alone (without the level shift) for the separate report
    psi_alone = min(PSIS, key=lambda ps: run(f"psi alone={ps}", cfg(**b0, psi=ps), days_c, "d_alone"))
    frozen = {"a_linear_wing": {"k": ka, "lam": la}, "base_mode_for_b_c_d": mode,
              "b_svi": {"svi_all_dev_sub": ms_all, "svi_out_dev_sub": ms_out, "wing_dev_sub": ma},
              "c_level_shift": {"lc": lc_best, "phi": phi_best}, "d_residual": {"psi_with_c": psi_best, "psi_alone": psi_alone}}
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(frozen, open(OUT / "frozen_config.json", "w"), indent=1)
    pd.DataFrame(log).to_csv(OUT / "dev_grid.csv", index=False)
    print(json.dumps(frozen, indent=1))


# ------------------------------------------------------------------ test
def test():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fz = json.load(open(OUT / "frozen_config.json"))
    S, h, dev, test_days = world()
    B = Bench(S)
    ka, la = fz["a_linear_wing"]["k"], fz["a_linear_wing"]["lam"]
    mode = fz["base_mode_for_b_c_d"]
    lc, phi = fz["c_level_shift"]["lc"], fz["c_level_shift"]["phi"]
    psi, psi_alone = fz["d_residual"]["psi_with_c"], fz["d_residual"]["psi_alone"]
    b0 = dict(mode=mode, k=ka, lam=la)
    bench = {
        "edge_value (reference)": None,
        "linear_wing k=3 lam=1 (reference)": cfg(),
        f"(a) linear_wing k={ka} lam={la}": cfg(k=ka, lam=la),
        "(b) SVI everywhere": cfg(mode="svi_all", k=ka, lam=la),
        "(b) SVI outside range only": cfg(mode="svi_out", k=ka, lam=la),
        f"(c) base + level shift (lc={lc}, phi={phi})": cfg(**b0, lc=lc, phi=phi),
        f"(d) base + own residual (psi={psi_alone})": cfg(**b0, psi=psi_alone),
        f"(c)+(d) stacked": cfg(**b0, lc=lc, phi=phi, psi=psi),
    }
    # the (d) / stacked rows use whichever base the development years chose; lc/phi/psi of 0 reduce them to that base
    names = list(bench) + ["jump_model_plus_misfit"]
    rows = []
    for t in test_days:
        S0, S1 = S[t], S[t + 1]
        preds = {}
        for nm, c in bench.items():
            preds[nm] = EP.pred_smile_scaled(S0, S1) if c is None else B.predict(t, c)
        preds["jump_model_plus_misfit"] = np.asarray(h["carry_res"][t], float)
        # same quote set as scripts/exp_wing_benchmark.py
        core = (EP.pred_smile_scaled(S0, S1), smile_linear_wings(S0, S1), preds["jump_model_plus_misfit"])
        ins = inside_mask(S0, S1)
        ok = np.all([np.isfinite(p) for p in core], axis=0) & np.isfinite(S1.iv)
        row = {"day": S1.day, "n_inside": int((ok & ins).sum()), "n_outside": int((ok & ~ins).sum())}
        for nm in names:
            p = preds[nm]
            if not np.all(np.isfinite(p[ok])):
                raise RuntimeError(f"{nm}: non-finite prediction on {S1.day}")
            for part, mk in (("all", ok), ("inside", ok & ins), ("outside", ok & ~ins)):
                row[f"{nm}__{part}"] = float(np.sqrt(np.mean((100 * (p[mk] - S1.iv[mk])) ** 2))) if mk.sum() else np.nan
        rows.append(row)
    d = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT / "per_day.csv", index=False)
    nq = int(d.n_inside.sum() + d.n_outside.sum())
    print(f"{len(d)} test days, {nq} quotes (expected 524959), inside share {d.n_inside.sum() / nq:.1%}")
    model = "jump_model_plus_misfit"
    res = []
    for part in ("all", "inside", "outside"):
        m = d[f"{model}__{part}"].notna() & d[f"{names[0]}__{part}"].notna()
        c = d.loc[m, f"{model}__{part}"].values
        for nm in names[:-1]:
            b = d.loc[m, f"{nm}__{part}"].values
            mean, lo, hi = boot(list(c - b))
            res.append({"quotes": part, "benchmark": nm, "days": int(m.sum()), "benchmark_rmse": float(b.mean()), "model_rmse": float(c.mean()),
                        "model_minus_benchmark": float(mean), "ci95_lo": float(lo), "ci95_hi": float(hi), "model_ahead_share_of_days": float((c < b).mean()),
                        "wilcoxon_p": float(wilcoxon(c, b).pvalue), "verdict": "model better" if hi < 0 else ("benchmark better" if lo > 0 else "tie (interval contains 0)")})
    r = pd.DataFrame(res)
    r.to_csv(OUT / "summary.csv", index=False)
    print(r.round(4).to_string(index=False))

    # sensitivity (NOT used for selection): test score of every (k, lam) cell and of the other settings
    sens = []
    for k in KS:
        for lam in LAMS:
            v = []
            for t in test_days:
                p = B.predict(t, cfg(k=k, lam=lam))
                ref = EP.pred_smile_scaled(S[t], S[t + 1])
                mk = np.isfinite(ref) & np.isfinite(S[t + 1].iv) & np.isfinite(p)
                v.append(np.sqrt(np.mean((100 * (p[mk] - S[t + 1].iv[mk])) ** 2)))
            sens.append({"k": k, "lam": lam, "test_mean_rmse": float(np.mean(v))})
    pd.DataFrame(sens).to_csv(OUT / "sensitivity_test_k_lam.csv", index=False)

    # figures
    plt.rcParams.update({"font.size": 17, "axes.titlesize": 19, "axes.labelsize": 18, "xtick.labelsize": 15, "ytick.labelsize": 15, "legend.fontsize": 15,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axs = plt.subplots(1, 3, figsize=(20, 7.5), sharey=True)
    ylab = [n.replace(" (reference)", "*") for n in names[:-1]]
    for ax, part, ttl in zip(axs, ("all", "inside", "outside"), ("All quotes", "Inside yesterday's range", "Outside yesterday's range")):
        sub = r[r.quotes == part].set_index("benchmark").loc[names[:-1]]
        yy = np.arange(len(sub))[::-1]
        ax.errorbar(sub.model_minus_benchmark, yy, xerr=[sub.model_minus_benchmark - sub.ci95_lo, sub.ci95_hi - sub.model_minus_benchmark], fmt="o", ms=10, capsize=6, lw=2.5, color="#1f77b4")
        ax.axvline(0, color="k", lw=1.5)
        ax.set_yticks(yy)
        ax.set_yticklabels(ylab)
        ax.set_title(ttl)
        ax.set_xlabel("model minus benchmark (vol pts)\nnegative = model better")
    fig.tight_layout()
    fig.savefig(OUT / "fig1_model_minus_benchmark.png", dpi=300)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(12, 7))
    w = 0.27
    xs = np.arange(len(names))
    for j, (part, col) in enumerate((("all", "#1f77b4"), ("inside", "#2a9d4a"), ("outside", "#d95f02"))):
        vals = [d[f"{n}__{part}"].mean() for n in names]
        ax.bar(xs + (j - 1) * w, vals, w, color=col, label=part)
    ax.set_xticks(xs)
    ax.set_xticklabels([n.replace(" (reference)", "*").replace("jump_model_plus_misfit", "MODEL") for n in names], rotation=35, ha="right", fontsize=13)
    ax.set_ylabel("mean daily IV RMSE (vol pts)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "fig2_rmse_by_benchmark.png", dpi=300)
    plt.close(fig)
    sg = pd.DataFrame(sens).pivot(index="k", columns="lam", values="test_mean_rmse")
    fig, ax = plt.subplots(figsize=(9.5, 6.5))
    im = ax.imshow(sg.values, cmap="viridis_r", aspect="auto")
    ax.set_xticks(range(len(LAMS)))
    ax.set_xticklabels(LAMS)
    ax.set_yticks(range(len(KS)))
    ax.set_yticklabels(KS)
    ax.set_xlabel("slope damping lam")
    ax.set_ylabel("edge quotes k")
    for i in range(len(KS)):
        for j in range(len(LAMS)):
            ax.text(j, i, f"{sg.values[i, j]:.3f}", ha="center", va="center", color="w", fontsize=13)
    ax.set_title("Linear-wing benchmark, test RMSE (not used for selection)", fontsize=16)
    fig.tight_layout()
    fig.savefig(OUT / "fig3_wing_grid_test.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "svifit":
        sh = (0, 1)
        if "--shard" in sys.argv:
            a, b = sys.argv[sys.argv.index("--shard") + 1].split("/")
            sh = (int(a), int(b))
        svifit(sh)
    elif cmd == "tune":
        tune()
    else:
        test()
