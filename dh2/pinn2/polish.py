"""Amendment 5 (EXPLORATORY): end-of-training polish of the 200,000-step differential ANN, paired per seed.
    python3 dh2/pinn2/polish.py A|B [seeds...]
A = 20,000 more Adam steps at batch 8192, constant lr 1e-5, EMA 0.999 (checkpoints m1polishA_dann_r3_s<seed>)
B = L-BFGS (strong Wolfe, history 20, <= 300 iterations) full-batch on a fixed 50,000-row training subset (checkpoints m1polishB_dann_r3_s<seed>)
Rows -> results/pinn2/tables/polish.csv (method 'dann_r3_200k_polishA' / '..._polishB'); scoring identical to M1 (real held-out chains)."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import model as MD  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn.surrogate import Surrogate  # noqa: E402
from dh2.pinn2 import evalfull as EF  # noqa: E402
from dh2.pinn2 import final as F  # noqa: E402
from dh2.pinn2 import labels as LB  # noqa: E402
from dh2.pinn2 import train2 as T2  # noqa: E402
from dh2.pinn2.model2 import DHNet2  # noqa: E402

CKPT = T2.CKPT
BASE = "m1long200k_dann_r3_s{s}"


def polish_a(cfg, dom, sets, chosen, s):
    oo = dict(chosen["dann_r3"])
    oo.update(steps=20_000, batch_data=8192, lr=1e-5, lr_end=1e-5, ema_decay=0.999, eval_every=5000, init_ckpt=str(CKPT / (BASE.format(s=s) + ".pt")))
    r = T2.train2(f"m1polishA_dann_r3_s{s}", cfg, dom, seed=s, opts=oo, val=sets["mix"], save=True, verbose=True)
    return Surrogate(r["model"], T2.D.net_domain(dom), r["info"], cfg["device"]), r["info"]["wall_s"]


def polish_b(cfg, dom, sets, chosen, s):
    import time
    dev = cfg["device"]; torch.set_num_threads(2)
    ck = torch.load(CKPT / (BASE.format(s=s) + ".pt"), map_location=dev)
    model = DHNet2(ck["domain"], **ck["net_cfg"]).to(dev); model.load_state_dict(ck["state"])
    full = TR.labelled(cfg, dom, "train"); full = dict(full); full.update(LB.train_derivative_labels(cfg, dom))
    idx = np.random.default_rng(777).choice(len(full["x"]), 50_000, replace=False)
    keys = ["x", "v1", "v2", "tau", "theta", "u", "vega", "ux", "u1", "u2"]
    dd = {k: torch.tensor(np.asarray(full[k])[idx], dtype=torch.float32, device=dev) for k in keys}
    with torch.no_grad():
        sd = torch.sqrt(MD.total_variance(dd["x"], dd["v1"], dd["v2"], dd["tau"], dd["theta"]).clamp_min(1e-10))
        dd["sx"] = dd["vega"] / sd; dd["sv"] = dd["vega"] * torch.sqrt(dd["tau"]) / (2 * sd)
    rng = np.random.default_rng(20_000 + s)
    bc = TR.to_t(TR._bc_inputs(50_000, dom, rng), ["x", "v1", "v2", "tau", "theta"], dev)
    lam_diff = float(chosen["dann_r3"]["lam_diff"])

    def loss():
        x = dd["x"].clone().requires_grad_(True); v1 = dd["v1"].clone().requires_grad_(True); v2 = dd["v2"].clone().requires_grad_(True)
        u = model(x, v1, v2, dd["tau"], dd["theta"])
        gx, g1, g2 = torch.autograd.grad(u.sum(), (x, v1, v2), create_graph=True)
        diff = (((gx - dd["ux"]) / dd["sx"]) ** 2 + ((g1 - dd["u1"]) / dd["sv"]) ** 2 + ((g2 - dd["u2"]) / dd["sv"]) ** 2).mean() / 3.0
        data = (((u - dd["u"]) / dd["vega"]) ** 2).mean()
        c = model.correction(bc["x"][:8192], bc["v1"][:8192], bc["v2"][:8192], bc["tau"][:8192], bc["theta"][:8192])
        sc = torch.where(bc["v1"][:8192] > 10.0, torch.full_like(c, 1e-3), torch.full_like(c, 2e-5))
        return data + lam_diff * diff + ((c / sc) ** 2).mean()

    opt = torch.optim.LBFGS(model.parameters(), lr=1.0, max_iter=20, history_size=20, line_search_fn="strong_wolfe")

    def closure():
        opt.zero_grad(); l = loss(); l.backward(); return l

    t0 = time.time(); good = copy.deepcopy(model.state_dict())
    for k in range(15):                                         # 15 x 20 = 300 iterations
        l = opt.step(closure)
        if not torch.isfinite(l):
            print("non-finite loss, stopping at outer step", k, flush=True); break
        good = copy.deepcopy(model.state_dict())
        u = TR.predict(model, sets["mix"], dev); e, m = TR.iv_errors(u, sets["mix"])
        print(f"[lbfgs s{s}] iter {20 * (k + 1)} loss {float(l):.3e} dev IV mean {TR.summarise(e, m).get('mean', float('nan')):.4f}", flush=True)
    model.load_state_dict(good)
    info = {"name": f"m1polishB_dann_r3_s{s}", "seed": s, "steps": 300, "dev_iv": TR.summarise(*TR.iv_errors(TR.predict(model, sets["mix"], dev), sets["mix"]))}
    torch.save({"state": {k: v.cpu() for k, v in model.state_dict().items()}, "net_cfg": ck["net_cfg"], "domain": ck["domain"], "info": info}, CKPT / f"m1polishB_dann_r3_s{s}.pt")
    return Surrogate(model, T2.D.net_domain(dom), info, dev), time.time() - t0


if __name__ == "__main__":
    which = sys.argv[1]
    seeds = [int(a) for a in sys.argv[2:]] or [0, 1, 2]
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg); EF.set_domain(dom)
    sets = V.eval_sets(cfg, dom)
    chosen = json.load(open(ROOT / "results" / "pinn2" / "chosen.json"))
    tab = F.TAB / "polish.csv"
    name = f"dann_r3_200k_polish{which}"
    for s in seeds:
        if (name, str(s)) in F.rows_done(tab, ("method", "seed")):
            print(name, s, "done"); continue
        sur, wall = (polish_a if which == "A" else polish_b)(cfg, dom, sets, chosen, s)
        row = F.full_eval(sur, sets, name, s, 20_000 if which == "A" else 300, wall)
        F.append(tab, F.M1_FIELDS, row)
        print(name, s, row["real_mean"], row["real_p95"], flush=True)
