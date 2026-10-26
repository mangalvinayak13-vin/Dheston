"""Amendment 2, long runs (EXPLORATORY, applied equally): the round-3 pick of each family trained for 100,000 steps, 3 seeds, same scoring as M1.
    python3 dh2/pinn2/final_long.py <method_r3> [seeds...]        e.g. dann_r3, ann_r3, pinn_new_r3, hybrid_r3
Rows -> results/pinn2/tables/m1_long_runs.csv under the method name '<method>_long100k'. Checkpoints are saved by train2 under 'm1long_<method>_s<seed>'."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn.surrogate import Surrogate  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2 import final as F  # noqa: E402
from dh2.pinn2 import train2 as T2  # noqa: E402

import os  # noqa: E402

STEPS = int(os.environ.get("LONG_STEPS", 100_000))        # default unchanged; LONG_STEPS=200000 gives '<method>_long200k' rows and 'm1long200k_*' checkpoints
K = STEPS // 1000
CK = "m1long" if STEPS == 100_000 else f"m1long{K}k"
BIGL = os.environ.get("LONG_BIG") == "1"                   # LONG_BIG=1: train on the 4,000,000-row label set (Amendment 3), rows '<method>_long<K>k_big4M', checkpoints 'm1longbig...'
if BIGL:
    CK = CK.replace("m1long", "m1longbig")
EMAL = os.environ.get("LONG_EMA") == "1"                   # LONG_EMA=1: weight averaging (decay 0.999); rows '<method>_long<K>k_ema999' (averaged weights) AND '..._ema999raw' (the same run's raw weights, paired)
if EMAL:
    CK = CK.replace("m1long", "m1longema")
if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    EF.set_domain(dom)
    sets = V.eval_sets(cfg, dom)
    chosen = json.load(open(ROOT / "results" / "pinn2" / "chosen.json"))
    method = sys.argv[1]
    seeds = [int(a) for a in sys.argv[2:]] or [0, 1, 2]
    tab = F.TAB / "m1_long_runs.csv"
    name = method + f"_long{K}k" + ("_big4M" if BIGL else "") + ("_ema999" if EMAL else "")
    for s in seeds:
        if (name, str(s)) in F.rows_done(tab, ("method", "seed")):
            print(name, s, "done"); continue
        oo = dict(chosen[method]); oo["steps"] = STEPS; oo["eval_every"] = 10000
        if BIGL:
            oo["big_labels"] = True
        if EMAL:
            oo["ema_decay"] = 0.999
        r = T2.train2(f"{CK}_{method}_s{s}", cfg, dom, seed=s, opts=oo, val=sets["mix"], save=True, verbose=True)
        sur = Surrogate(r["model"], T2.D.net_domain(dom), r["info"], cfg["device"])
        row = F.full_eval(sur, sets, name, s, STEPS, r["info"]["wall_s"])
        F.append(tab, F.M1_FIELDS, row)
        print(name, s, row["real_mean"], row["real_p95"], flush=True)
        if EMAL:                                           # the same run's raw weights, scored identically (paired comparison)
            sur_raw = Surrogate(r["model_raw"], T2.D.net_domain(dom), r["info"], cfg["device"])
            row_raw = F.full_eval(sur_raw, sets, name + "raw", s, STEPS, r["info"]["wall_s"])
            F.append(tab, F.M1_FIELDS, row_raw)
            print(name + "raw", s, row_raw["real_mean"], row_raw["real_p95"], flush=True)
