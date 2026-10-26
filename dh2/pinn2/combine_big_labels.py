"""Combine the original 1,000,000-row training set (+ its derivative labels) with the three new shards into data/cache/pinn2/train_big.npz (4,000,000 rows).
The original rows come first and keep their order, so a run with n_data = 1,000,000 on this file equals the original training set.
Keys: x, v1, v2, tau, theta, u, vega, ux, u1, u2 (float32 except u float64).  Rows come in blocks of 8 strikes sharing (theta, v1, v2, tau)."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2 import labels as LB  # noqa: E402

CACHE = ROOT / "data" / "cache" / "pinn2"
if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    base = TR.labelled(cfg, dom, "train")
    dl = LB.train_derivative_labels(cfg, dom)
    keys = ("x", "v1", "v2", "tau", "theta", "u", "vega")
    parts = {k: [np.asarray(base[k])] for k in keys}
    parts.update({k: [np.asarray(dl[k])] for k in ("ux", "u1", "u2")})
    for s in (1, 2, 3):
        z = np.load(CACHE / f"big_shard{s}.npz")
        for k in list(parts):
            parts[k].append(z[k])
    out = {k: np.concatenate(v) for k, v in parts.items()}
    out = {k: (v.astype(np.float64) if k == "u" else v.astype(np.float32)) for k, v in out.items()}
    n = len(out["x"])
    assert all(len(v) == n for v in out.values()) and n % 8 == 0, (n, {k: len(v) for k, v in out.items()})
    np.savez(CACHE / "train_big.tmp.npz", **out)
    (CACHE / "train_big.tmp.npz").replace(CACHE / "train_big.npz")
    print("train_big.npz:", n, "rows")
