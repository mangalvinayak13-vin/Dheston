"""Extra exact training labels for the 'more labels' experiment (run 4, user approved): prices AND exact derivative labels, one shard per process.

    python3 dh2/pinn2/gen_big_labels.py <shard> [rows]     shard 1,2,3 -> seeds 3001, 3002, 3003, 1,000,000 rows each (125,000 blocks of 8 strikes)

Same generator, domain, parameter sampler, strike sampler and pricer as the original 1,000,000-row training set (dh2.pinn.data.make_dataset, seed 1000), with NEW seeds that do not
collide with any existing set (train 1000, val 2000, box 2001).  Output: data/cache/pinn2/big_shard<k>.npz (x, v1, v2, tau, theta, u, vega, ux, u1, u2).  Resumable per shard
(skips a finished shard).  Combine with dh2/pinn2/combine_big_labels.py.  CPU only, one process per shard (BLAS 1 thread)."""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2 import labels as LB  # noqa: E402

CACHE = ROOT / "data" / "cache" / "pinn2"
if __name__ == "__main__":
    shard = int(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1_000_000
    f = CACHE / f"big_shard{shard}.npz"
    if f.exists():
        print("shard", shard, "already done"); sys.exit(0)
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    d = cfg["data"]
    t0 = time.time()
    out = D.make_dataset(n, dom, 3000 + shard, d["n_x_per"], cfg["domain"]["p_emp"])
    print(f"shard {shard}: {len(out['x'])} price labels in {time.time() - t0:.0f}s", flush=True)
    m = d["n_x_per"]
    k = len(out["x"]) // m
    th = out["theta"].reshape(k, m, 8)[:, 0]
    v1 = out["v1"].reshape(k, m)[:, 0]; v2 = out["v2"].reshape(k, m)[:, 0]; tau = out["tau"].reshape(k, m)[:, 0]
    x = out["x"].reshape(k, m)
    der = {kk: np.empty((k, m)) for kk in ("ux", "u1", "u2")}
    step = 5000
    for s in range(0, k, step):
        r = LB.derivative_labels(th[s:s + step], v1[s:s + step], v2[s:s + step], tau[s:s + step], x[s:s + step])
        for kk in der:
            der[kk][s:s + step] = r[kk]
        print(f"shard {shard} derivative labels {min(s + step, k)}/{k}  {time.time() - t0:.0f}s", flush=True)
    keep = {kk: out[kk].astype(np.float32 if kk != "u" else np.float64) for kk in ("x", "v1", "v2", "tau", "theta", "u", "vega")}
    keep.update({kk: v.reshape(-1).astype(np.float32) for kk, v in der.items()})
    np.savez(CACHE / f"big_shard{shard}.tmp.npz", **keep)
    os.replace(CACHE / f"big_shard{shard}.tmp.npz", f)
    print(f"shard {shard} done in {time.time() - t0:.0f}s", flush=True)
