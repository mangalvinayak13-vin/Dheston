"""Final runs of the protocol.  Options of each method come from results/pinn2/chosen.json (written after the development probes).
  python3 dh2/pinn2/final.py m1 <method> [seeds...]     M1 (+M3, M4): 1e6 labels, final_steps steps, checkpoints saved, rows -> tables/m1_runs.csv
  python3 dh2/pinn2/final.py m1ref                      the existing results/pinn checkpoints (dat_s*, hyb_s*) scored by the same code
  python3 dh2/pinn2/final.py m2 <method> <size> [seeds] M2: n labelled rows, m2_steps steps, no checkpoint, rows -> tables/m2_runs.csv
Methods: ann, dann, pinn_old, pinn_new (pinn_old = lam_pde 0.1 with the results/pinn settings, same steps as the others).
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn.surrogate import Surrogate  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2 import train2 as T2  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402

TAB = ROOT / "results" / "pinn2" / "tables"
M1_FIELDS = ["method", "seed", "steps", "wall_s", "dev_mean", "dev_p95", "real_mean", "real_median", "real_p95", "real_p99", "real_max",
             "box_mean", "box_p95", "gamma_med", "gamma_p95", "gamma_mean", "delta_med", "delta_p95", "vega1_med", "vega1_p95",
             "res_median", "res_p95", "res_p99", "res_rms", "arb_convex", "arb_monotone", "arb_calendar", "arb_worst_convex"]
M2_FIELDS = ["method", "size", "seed", "steps", "wall_s", "dev_mean", "real_mean", "real_median", "real_p95", "real_max"]


def rows_done(path, keys):
    if not Path(path).exists():
        return set()
    return {tuple(str(r[k]) for k in keys) for r in csv.DictReader(open(path))}


def append(path, fields, row):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    new = not Path(path).exists()
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in fields})


def full_eval(sur, sets, method, seed, steps, wall):
    ev = EF.iv_metrics(sur, sets, ("mix", "real", "box"))
    row = {"method": method, "seed": seed, "steps": steps, "wall_s": round(wall, 1), "dev_mean": ev["mix"]["mean"], "dev_p95": ev["mix"]["p95"],
           "real_mean": ev["real"]["mean"], "real_median": ev["real"]["median"], "real_p95": ev["real"]["p95"], "real_p99": ev["real"]["p99"],
           "real_max": ev["real"]["max"], "box_mean": ev["box"]["mean"], "box_p95": ev["box"]["p95"]}
    row.update(EF.greek_stats(sur, sets)); row.update(EF.pde_stats(sur, sets)); row.update(EF.arb_stats(sur, sets))
    return row


def method_opts(method, chosen):
    return dict(chosen[method])


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    c2 = yaml.safe_load(open(ROOT / "configs" / "pinn2.yaml"))
    EF.set_domain(dom)
    sets = V.eval_sets(cfg, dom)
    val = sets["mix"]
    mode = sys.argv[1]
    if mode == "m1ref":
        for method, pref in (("old_ann", "dat_s"), ("old_pinn", "hyb_s")):
            for s in range(3):
                if (method, str(s)) in rows_done(TAB / "m1_runs.csv", ("method", "seed")):
                    continue
                sur = load_surrogate(TR.CKPT / f"{pref}{s}.pt", cfg["device"])
                info = sur.info
                r = full_eval(sur, sets, method, s, info["steps"], info["wall_s"])
                append(TAB / "m1_runs.csv", M1_FIELDS, r); print(method, s, r["real_mean"], r["dev_mean"], flush=True)
    else:
        chosen = json.load(open(ROOT / "results" / "pinn2" / "chosen.json"))
        method = sys.argv[2]
        o = method_opts(method, chosen)
        if mode == "m1":
            seeds = [int(a) for a in sys.argv[3:]] or c2["seeds"]
            for s in seeds:
                if (method, str(s)) in rows_done(TAB / "m1_runs.csv", ("method", "seed")):
                    print(method, s, "done"); continue
                oo = dict(o); oo["steps"] = c2["final_steps"]; oo["eval_every"] = 5000
                r = T2.train2(f"m1_{method}_s{s}", cfg, dom, seed=s, opts=oo, val=val, save=True, verbose=True)
                sur = Surrogate(r["model"], T2.D.net_domain(dom), r["info"], cfg["device"])
                row = full_eval(sur, sets, method, s, oo["steps"], r["info"]["wall_s"])
                append(TAB / "m1_runs.csv", M1_FIELDS, row); print(method, s, row["real_mean"], row["real_p95"], flush=True)
        elif mode == "m2":
            sizes = [int(sys.argv[3])] if len(sys.argv) > 3 else c2["m2_sizes"]
            seeds = [int(a) for a in sys.argv[4:]] or c2["seeds"]
            for n in sizes:
                for s in seeds:
                    if (method, str(n), str(s)) in rows_done(TAB / "m2_runs.csv", ("method", "size", "seed")):
                        continue
                    oo = dict(o); oo["steps"] = c2["m2_steps"]; oo["n_data"] = n; oo["eval_every"] = 10 ** 9
                    r = T2.train2(f"m2_{method}_{n}_s{s}", cfg, dom, seed=s, opts=oo, val=val, verbose=False)
                    sur = Surrogate(r["model"], T2.D.net_domain(dom), r["info"], cfg["device"])
                    ev = EF.iv_metrics(sur, sets, ("mix", "real"))
                    row = {"method": method, "size": n, "seed": s, "steps": oo["steps"], "wall_s": round(r["info"]["wall_s"], 1), "dev_mean": ev["mix"]["mean"],
                           "real_mean": ev["real"]["mean"], "real_median": ev["real"]["median"], "real_p95": ev["real"]["p95"], "real_max": ev["real"]["max"]}
                    append(TAB / "m2_runs.csv", M2_FIELDS, row); print(method, n, s, round(row["real_mean"], 4), round(row["wall_s"]), "s", flush=True)
