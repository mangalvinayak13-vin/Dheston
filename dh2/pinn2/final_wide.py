"""Driver of the wide-box surrogate (plan Step 4).  Settings: configs/pinn3.yaml.  Protocol: results/pinn_wide/PROTOCOL.md.

    python3 dh2/pinn2/final_wide.py domain                  # build results/pinn_wide/domain.json; coverage of the fitted days (old box vs wide box)
    python3 dh2/pinn2/final_wide.py labels [workers]        # train / val / holdout label sets with exact derivatives (data/cache/pinn_wide/)
    python3 dh2/pinn2/final_wide.py probe                   # the pre-registered ablation: lam_sens 0 vs 0.003, 30k steps, seed 0 (development set only)
    python3 dh2/pinn2/final_wide.py train [seeds...]        # the recipe for train.steps (400k), EMA: results/pinn_wide/checkpoints/wide_<recipe>_s<seed>.pt
    python3 dh2/pinn2/final_wide.py eval                    # accuracy of the wide ensemble on the val / holdout sets and the validity sets S and W
Device: DH_DEVICE (default: configs/pinn.yaml device, 'mps' on the project's Mac; 'cpu' elsewhere).  WIDE_STEPS overrides train.steps (smoke runs).
The real held-out chains (2021) and the jump-mixing check need the NSE data / the full parameter files: dh2/pinn/validate.py eval sets and
exp_jumpmix_check.py (run with the wide ensemble) do those.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2 import train2 as T2  # noqa: E402
from dh2.pinn2 import wide as W  # noqa: E402

CK = W.OUT / "checkpoints"
TAB = W.OUT / "tables"


def _cfgs():
    cfg3 = W.load_cfg()
    base = TR.load_cfg()                                     # device and threads of configs/pinn.yaml
    base["device"] = os.environ.get("DH_DEVICE", base.get("device", "cpu"))
    return cfg3, base


def _domain():
    f = W.OUT / "domain.json"
    return W.load_domain() if f.exists() else W.build_wide_domain()


def cmd_domain():
    dom = W.build_wide_domain()
    f = W.save_domain(dom)
    cov = W.coverage(dom)
    TAB.mkdir(parents=True, exist_ok=True)
    cov.to_csv(TAB / "coverage.csv", index=False)
    lo, hi = D.domain_theta_bounds(dom)
    print(f"wrote {f}")
    print(pd.DataFrame({"param": D.THETA_NAMES, "lo": lo, "hi": hi}).to_string(index=False))
    print(cov.to_string(index=False))


def cmd_labels(workers: int = 1):
    cfg3, _ = _cfgs()
    dom = _domain()
    for kind in ("val", "holdout", "train"):
        lab, f = W.labels(dom, kind, cfg3, workers)
        print(kind, len(lab["x"]), "rows ->", f, flush=True)


def _opts(cfg3, steps, extra=None):
    chosen = json.loads((ROOT / "results" / "pinn2" / "chosen.json").read_text())
    o = dict(chosen[cfg3["train"]["recipe"]])
    o.update(steps=int(steps), eval_every=min(int(cfg3["train"]["eval_every"]), int(steps)), ckpt_dir=str(CK), tab_dir=str(TAB))
    o.update(extra or {})
    return o


def _train(name, seed, opts):
    cfg3, base = _cfgs()
    dom = _domain()
    _, f_train = W.labels(dom, "train", cfg3)
    val, _ = W.labels(dom, "val", cfg3)
    opts = dict(opts, labels_npz=str(f_train))
    r = T2.train2(name, base, dom, seed=seed, opts=opts, device=base["device"], val=val, save=True, verbose=True)
    return r["info"]


def cmd_probe():
    cfg3, _ = _cfgs()
    p = cfg3["probe"]
    rows = []
    for lam in p["lam_sens"]:
        info = _train(f"probe_sens{lam:g}_s{p['seed']}", p["seed"], _opts(cfg3, int(os.environ.get("WIDE_STEPS", p["steps"])), {"lam_sens": float(lam)}))
        rows.append({"lam_sens": lam, **{f"dev_iv_{k}": v for k, v in info["dev_iv"].items()}, "wall_s": info["wall_s"]})
    TAB.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(TAB / "probe_sens.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))


def cmd_train(seeds):
    cfg3, _ = _cfgs()
    t = cfg3["train"]
    steps = int(os.environ.get("WIDE_STEPS", t["steps"]))
    lam = json.loads((TAB / "probe_choice.json").read_text())["lam_sens"] if (TAB / "probe_choice.json").exists() else 0.0
    for s in seeds or t["seeds"]:
        name = f"wide_{t['recipe']}_s{s}"
        if (CK / f"{name}.pt").exists():
            print(name, "exists"); continue
        info = _train(name, s, _opts(cfg3, steps, {"ema_decay": float(t["ema_decay"]), "lam_sens": float(lam)}))
        print(name, info["dev_iv"], flush=True)


def cmd_eval():
    from dh2.pinn.surrogate import EnsembleSurrogate
    import pickle
    cfg3, _ = _cfgs()
    dom = _domain()
    paths = sorted(CK.glob("wide_*_s*.pt"))
    if not paths:
        raise SystemExit("no wide checkpoints yet")
    ens = EnsembleSurrogate.load(paths)
    rows = []
    for kind in ("val", "holdout"):
        lab, _ = W.labels(dom, kind, cfg3)
        u = ens.price_normalized(lab["x"], lab["v1"], lab["v2"], lab["tau"], lab["theta"])
        err, mask = TR.iv_errors(u, lab)
        rows.append({"set": f"wide {kind}", **TR.summarise(err, mask)})
    for vname in ("validity400", "validity"):                                  # results/pinn2's synthetic sets S (sigma2 sweep) and W (wide)
        f = ROOT / "results" / "pinn2" / vname / "_sets.pkl"
        if not f.exists():
            continue
        sets = pickle.load(open(f, "rb"))
        for sname, s in (sets.items() if isinstance(sets, dict) else []):
            if not isinstance(s, dict) or "x" not in s:
                continue
            u = ens.price_normalized(s["x"], s["v1"], s["v2"], s["tau"], s["theta"])
            inside = ens.in_domain(s["x"], s["v1"], s["v2"], s["tau"], s["theta"])
            err, mask = TR.iv_errors(u, s)
            rows.append({"set": f"{vname}:{sname} (inside new box)", **TR.summarise(err, mask & inside), "share_inside": float(inside.mean())})
        break
    try:                                                   # acceptance 1: the 2021 real held-out chains of results/pinn2 (needs the walk-forward fits and the NSE data)
        from dh2.pinn import validate as V
        from dh2.pinn2 import evalfull as EF
        base = TR.load_cfg()
        old_dom = TR.get_domain(base)
        EF.set_domain(old_dom)
        sets = V.eval_sets(base, old_dom)
        ev = EF.iv_metrics(ens, sets, ("real",))["real"]
        rows.append({"set": "real held-out chains 2021 (results/pinn2 M1 set)", **ev,
                     "accept_max": cfg3["accept"]["real_heldout_mean_max_ratio"] * 0.0060})
    except Exception as e:                                 # a container without the data: say so instead of guessing
        rows.append({"set": f"real held-out chains: not available here ({type(e).__name__}: {e})"})
    TAB.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(TAB / "eval.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "domain":
        cmd_domain()
    elif c == "labels":
        cmd_labels(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    elif c == "probe":
        cmd_probe()
    elif c == "train":
        cmd_train([int(a) for a in sys.argv[2:]])
    elif c == "eval":
        cmd_eval()
    else:
        raise SystemExit(__doc__)
