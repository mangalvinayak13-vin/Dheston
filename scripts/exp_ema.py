"""Weight averaging (EMA) probe (EXPLORATORY, development set only, rule fixed before running).

    python3 scripts/exp_ema.py

Idea (research brief, Oct 2026): keep a running average of the weights during training and use it for prediction; usually a small, free gain.
Design: the round-3/4 picks of the two contenders, 12,000 steps, seeds 0 and 1, with ema_decay in {0.999, 0.9999}; every run scores BOTH the raw weights and the averaged weights on the
development 'mix' set at the end (same run, same data order -> an exactly paired comparison).  Rows -> results/pinn2/tables/ema_probes.csv.
Decision rule (fixed now): adopt EMA for a method if the mean development error of the averaged weights is at least 3% below the raw weights' mean over the two seeds, for the same decay in BOTH seeds.
Nothing is scored on the held-out chains here."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2 import train2 as T2  # noqa: E402

OUT = ROOT / "results" / "pinn2" / "tables" / "ema_probes.csv"
FIELDS = ["method", "decay", "seed", "steps", "wall_s", "dev_mean_raw", "dev_mean_ema", "dev_p95_raw", "dev_p95_ema", "gain_pct"]
CH = json.load(open(ROOT / "results" / "pinn2" / "chosen.json"))
METHODS = {"dann_r3": CH["dann_r3"], "hybrid_r3": CH["hybrid_r3"]}


def done():
    return {(r["method"], r["decay"], r["seed"]) for r in csv.DictReader(open(OUT))} if OUT.exists() else set()


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    val = TR.labelled(cfg, dom, "val")
    for method, opts in METHODS.items():
        for decay in (0.999, 0.9999):
            for seed in (0, 1):
                if (method, str(decay), str(seed)) in done():
                    continue
                o = dict(opts); o.update(steps=12000, eval_every=10 ** 9, ema_decay=decay)
                r = T2.train2(f"ema_{method}_{decay}_s{seed}", cfg, dom, seed=seed, opts=o, val=val, verbose=False)
                i = r["info"]
                row = {"method": method, "decay": decay, "seed": seed, "steps": 12000, "wall_s": round(i["wall_s"], 1), "dev_mean_raw": i["dev_iv_raw"]["mean"],
                       "dev_mean_ema": i["dev_iv"]["mean"], "dev_p95_raw": i["dev_iv_raw"]["p95"], "dev_p95_ema": i["dev_iv"]["p95"]}
                row["gain_pct"] = 100 * (1 - row["dev_mean_ema"] / row["dev_mean_raw"])
                new = not OUT.exists()
                with open(OUT, "a", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=FIELDS)
                    if new:
                        w.writeheader()
                    w.writerow(row)
                print(method, decay, seed, f"raw {row['dev_mean_raw']:.4f} ema {row['dev_mean_ema']:.4f} gain {row['gain_pct']:+.1f}%", flush=True)
