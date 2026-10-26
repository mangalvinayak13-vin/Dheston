"""Amendment 4 confirmation: a method's round-3/4 pick with weight averaging (ema_decay 0.999), 30,000 steps, 3 seeds, scored exactly like M1 (EXPLORATORY).
    python3 dh2/pinn2/final_ema.py <method> [seeds...]        e.g. hybrid_r3
Rows -> results/pinn2/tables/m1_ema_runs.csv under '<method>_ema999'; the AVERAGED weights are what is saved ('m1ema_<method>_s<seed>') and scored."""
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
    tab = F.TAB / "m1_ema_runs.csv"
    name = method + "_ema999"
    for s in seeds:
        if (name, str(s)) in F.rows_done(tab, ("method", "seed")):
            print(name, s, "done"); continue
        oo = dict(chosen[method]); oo["steps"] = 30000; oo["eval_every"] = 5000; oo["ema_decay"] = 0.999
        r = T2.train2(f"m1ema_{method}_s{s}", cfg, dom, seed=s, opts=oo, val=sets["mix"], save=True, verbose=True)
        sur = Surrogate(r["model"], T2.D.net_domain(dom), r["info"], cfg["device"])
        row = F.full_eval(sur, sets, name, s, 30000, r["info"]["wall_s"])
        F.append(tab, F.M1_FIELDS, row)
        print(name, s, row["real_mean"], row["real_p95"], "| raw-weights dev", r["info"]["dev_iv_raw"]["mean"], "ema dev", r["info"]["dev_iv"]["mean"], flush=True)
