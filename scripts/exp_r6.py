"""Amendment 4 probes (development set only; rule registered in results/pinn2/PROTOCOL.md before running).

    python3 scripts/exp_r6.py       # waits for scripts/exp_ema.py to finish, then runs the probes one after another; rows -> results/pinn2/tables/r6_probes.csv, decision -> r6_decision.txt

Families: dann_r3 and hybrid_r3 (chosen.json), 12,000 steps, seeds 0 and 1.  Base rows are the family's own probes in probes2.csv (same seeds).
"""
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2 import train2 as T2  # noqa: E402

TAB = ROOT / "results" / "pinn2" / "tables"
OUT = TAB / "r6_probes.csv"
CH = json.load(open(ROOT / "results" / "pinn2" / "chosen.json"))
PROBES = {
    "R6_D_wx30": ("dann_r3", {"diff_w": [30.0, 1.0, 1.0]}),
    "R6_D_hub3": ("dann_r3", {"diff_huber": 3.0}),
    "R6_D_wx30_hub3": ("dann_r3", {"diff_w": [30.0, 1.0, 1.0], "diff_huber": 3.0}),
    "R6_D_ld0.01_wx30": ("dann_r3", {"lam_diff": 0.01, "diff_w": [30.0, 1.0, 1.0]}),
    "R6_H_warm6": ("hybrid_r3", {"warm_frac": 0.6, "anneal_frac": 0.2}),
    "R6_H_warm4": ("hybrid_r3", {"warm_frac": 0.4, "anneal_frac": 0.2}),
    "R6_H_wx30": ("hybrid_r3", {"diff_w": [30.0, 1.0, 1.0]}),
    "R6_H_hub3": ("hybrid_r3", {"diff_huber": 3.0}),
    "R6_H_wx30_warm6": ("hybrid_r3", {"diff_w": [30.0, 1.0, 1.0], "warm_frac": 0.6, "anneal_frac": 0.2}),
}
BASE_ROW = {"dann_r3": "R3_D_lr2e-3_end3e-5", "hybrid_r3": "R4_H1"}
SEEDS = (0, 1)


def done():
    return {(r["name"], r["seed"]) for r in csv.DictReader(open(OUT))} if OUT.exists() else set()


def wait_for_ema():
    while subprocess.run(["pgrep", "-f", "scripts/exp_ema.py"], capture_output=True).returncode == 0:
        time.sleep(60)


def decide():
    base = {}
    for r in csv.DictReader(open(TAB / "probes2.csv")):
        for fam, nm in BASE_ROW.items():
            if r["name"] == nm:
                base[fam] = [float(x) for x in r["opts"].split("seeds=")[1].split(",")]
    rows = list(csv.DictReader(open(OUT)))
    lines = ["Amendment 4 decision (rule: >=5% below the family pick on the same seeds AND both seeds below it)"]
    for name, (fam, _) in PROBES.items():
        v = [float(r["dev_mean"]) for r in sorted([r for r in rows if r["name"] == name], key=lambda r: r["seed"])]
        if len(v) < 2 or fam not in base:
            lines.append(f"{name}: incomplete"); continue
        b = base[fam]
        gain = 100 * (1 - (sum(v) / 2) / (sum(b) / 2))
        ok = gain >= 5 and v[0] < b[0] and v[1] < b[1]
        lines.append(f"{name}: dev {v[0]:.4f}/{v[1]:.4f} vs base {b[0]:.4f}/{b[1]:.4f} gain {gain:+.1f}% -> {'ADOPT for 3-seed confirmation' if ok else 'not adopted'}")
    (TAB / "r6_decision.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    wait_for_ema()
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    val = TR.labelled(cfg, dom, "val")
    for name, (fam, change) in PROBES.items():
        for seed in SEEDS:
            if (name, str(seed)) in done():
                continue
            o = dict(CH[fam]); o.update(change); o.update(steps=12000, eval_every=10 ** 9)
            r = T2.train2("r6_" + name, cfg, dom, seed=seed, opts=o, val=val, verbose=False)
            i = r["info"]
            new = not OUT.exists()
            with open(OUT, "a", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=["name", "family", "seed", "steps", "wall_s", "dev_mean", "dev_p95", "change"])
                if new:
                    w.writeheader()
                w.writerow({"name": name, "family": fam, "seed": seed, "steps": 12000, "wall_s": round(i["wall_s"], 1), "dev_mean": i["dev_iv"]["mean"], "dev_p95": i["dev_iv"]["p95"], "change": json.dumps(change)})
            print(name, seed, f"dev {i['dev_iv']['mean']:.4f}", flush=True)
    decide()
