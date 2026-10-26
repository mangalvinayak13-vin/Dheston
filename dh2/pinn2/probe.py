"""Development probes: python3 dh2/pinn2/probe.py <group> [<name> ...]  (groups and candidates in configs/pinn2.yaml; or --opts name='{json}' for combinations).
Each probe: seed 0, probe_steps steps, full 1e6 labels, scored on the DEVELOPMENT "mix" set only.  Rows are appended to results/pinn2/tables/probes.csv
(a probe whose name is already there is skipped)."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2 import train2 as T2  # noqa: E402

OUT = ROOT / "results" / "pinn2" / "tables" / "probes.csv"
FIELDS = ["name", "steps", "wall_s", "dev_mean", "dev_p95", "dev_max", "opts"]


def done_names():
    if not OUT.exists():
        return set()
    return {r["name"] for r in csv.DictReader(open(OUT))}


def append(row: dict):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    new = not OUT.exists()
    with open(OUT, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def run_probe(name: str, opts: dict, cfg, dom, c2, val, seed: int = 0):
    if name in done_names():
        print(name, "already done", flush=True); return
    o = dict(opts); o.setdefault("steps", c2["probe_steps"])
    r = T2.train2("probe_" + name.replace(".", "_"), cfg, dom, seed=seed, opts=o, val=val, verbose=False)
    i = r["info"]
    append({"name": name, "steps": i["steps"], "wall_s": round(i["wall_s"], 1), "dev_mean": i["dev_iv"]["mean"], "dev_p95": i["dev_iv"]["p95"],
            "dev_max": i["dev_iv"]["max"], "opts": json.dumps(opts)})
    print(f"{name}: dev mean {i['dev_iv']['mean']:.4f} p95 {i['dev_iv']['p95']:.4f} max {i['dev_iv']['max']:.2f}  {i['wall_s']:.0f}s", flush=True)


def run_round2(name: str, opts: dict, cfg, dom, val, steps: int = 12000, seeds=(0, 1)):
    """Round 2: 12,000 steps, seeds 0 and 1 (dev score = mean of the two); rows -> tables/probes2.csv."""
    out = OUT.parent / "probes2.csv"
    done = {r["name"] for r in csv.DictReader(open(out))} if out.exists() else set()
    if name in done:
        print(name, "already done", flush=True); return
    res = []
    for s in seeds:
        o = dict(opts); o["steps"] = steps; o["eval_every"] = 10 ** 9
        r = T2.train2("probe2_" + name.replace(".", "_"), cfg, dom, seed=s, opts=o, val=val, verbose=False)
        res.append(r["info"])
    m = [i["dev_iv"]["mean"] for i in res]
    row = {"name": name, "steps": steps, "wall_s": round(sum(i["wall_s"] for i in res) / len(res), 1), "dev_mean": sum(m) / len(m),
           "dev_p95": sum(i["dev_iv"]["p95"] for i in res) / len(res), "dev_max": max(i["dev_iv"]["max"] for i in res),
           "opts": json.dumps(opts) + " seeds=" + ",".join(f"{x:.4f}" for x in m)}
    new = not out.exists()
    with open(out, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    print(f"{name}: dev mean {row['dev_mean']:.4f} (seeds {m}) p95 {row['dev_p95']:.4f} {row['wall_s']:.0f}s/run", flush=True)


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    c2 = yaml.safe_load(open(ROOT / "configs" / "pinn2.yaml"))
    val = TR.labelled(cfg, dom, "val")
    args = sys.argv[1:]
    if args and args[0] == "--round2":                              # --round2 name '{json}' [name '{json}' ...]
        for nm, js in zip(args[1::2], args[2::2]):
            run_round2(nm, json.loads(js), cfg, dom, val)
    elif args and args[0] == "--opts":                              # --opts name '{"lam_pde":0.1,...}' [name2 '{...}' ...]
        for nm, js in zip(args[1::2], args[2::2]):
            run_probe(nm, json.loads(js), cfg, dom, c2, val)
    else:
        group = c2["probes"][args[0]]
        names = args[1:] or list(group)
        for nm in names:
            run_probe(nm, group[nm], cfg, dom, c2, val)
