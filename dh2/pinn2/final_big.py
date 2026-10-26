"""Amendment 3: the 4,000,000-label experiment (EXPLORATORY).  Same options as the method's 1M-label finals (chosen.json), 30,000 steps, 3 seeds; only big_labels=True is added.
    python3 dh2/pinn2/final_big.py <method>  [seeds...]     e.g. dann_r3, hybrid_r3, hybrid_r5, ann_r3, pinn_new_r3
Rows -> results/pinn2/tables/m1_big_runs.csv under '<method>_big4M'; checkpoints 'm1big_<method>_s<seed>'."""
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

if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    EF.set_domain(dom)
    sets = V.eval_sets(cfg, dom)
    chosen = json.load(open(ROOT / "results" / "pinn2" / "chosen.json"))
    method = sys.argv[1]
    seeds = [int(a) for a in sys.argv[2:]] or [0, 1, 2]
    tab = F.TAB / "m1_big_runs.csv"
    name = method + "_big4M"
    for s in seeds:
        if (name, str(s)) in F.rows_done(tab, ("method", "seed")):
            print(name, s, "done"); continue
        oo = dict(chosen[method]); oo["steps"] = 30000; oo["eval_every"] = 5000; oo["big_labels"] = True
        r = T2.train2(f"m1big_{method}_s{s}", cfg, dom, seed=s, opts=oo, val=sets["mix"], save=True, verbose=True)
        sur = Surrogate(r["model"], T2.D.net_domain(dom), r["info"], cfg["device"])
        row = F.full_eval(sur, sets, name, s, 30000, r["info"]["wall_s"])
        F.append(tab, F.M1_FIELDS, row)
        print(name, s, row["real_mean"], row["real_p95"], flush=True)
