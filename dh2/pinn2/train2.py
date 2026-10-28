"""One training loop for every method of work package B2 (ANN, differential ANN, old PINN, new PINN variants), so that they differ only in their options.

Loss = lam_data * data + lam_diff * diff + lam_pde(t) * pde + lam_bc * bc, everything in (volatility points)^2:
  data  mean(((u - u*)/vega_pt)^2)                           exact prices (vega-weighted: to first order the IV error)
  diff  mean over {u_x, u_v1, u_v2} of ((du - du*)/s)^2      exact derivatives from labels.py ('differential machine learning'); s = vega_pt/sd, vega_pt sqrt(tau)/(2 sd)
  pde   see 'pde_norm':  'vol' = tau R / max(vega_pt, floor) (results/pinn), 'huber' = same with a Huber penalty, 'wvega' = same with weight vega/(vega + c),
        'rel' = 100 tau R / (tau (|u_tau| + sum |terms|) + vega scale)  (dimensionless relative residual)
        optional causal weighting in tau (Wang, Sankaran, Perdikaris 2022), tau-curriculum (collocation tau cap grows), warm start (the first warm_frac of
        the steps are data-only) and annealing of lam_pde, collocation 'near' (near the money, short maturities).
  bc    asymptotic penalty of results/pinn (correction vanishes in far wings / huge variance)
  sens  (optional, lam_sens > 0; the wide-box ablation of results/pinn_wide) mean over the 8 structural parameters of ((du/dtheta_j - label_j) d_j / vega_pt)^2,
        d_j = 5% of theta_j's box width (the calibrator's own variable scale): exact sensitivities from dh2.pricegrad (labels_npz must carry 'uth')
Options for other label sets (defaults keep the original behaviour): labels_npz (a prepared .npz with the label arrays, e.g. dh2/pinn2/wide.py),
ckpt_dir / tab_dir (where save=True writes).
Equal compute between methods = the same `steps` (and batch sizes); the wall time is returned so extra cost is visible.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import model as MD  # noqa: E402
from dh2.pinn import pde as PDE  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2 import labels as LB  # noqa: E402
from dh2.pinn2.model2 import DHNet2  # noqa: E402

RES = ROOT / "results" / "pinn2"
CKPT = RES / "checkpoints"
TAB = RES / "tables"
PROG = ROOT / "logs" / "progress"

NET_KEYS = ("width", "depth", "act", "g", "out_scale", "param", "iv_scale")
DEFAULTS = dict(
    width=256, depth=5, act="silu", g="vegat", out_scale=0.05, param="price", iv_scale=1.0,
    lr=4e-3, lr_end=2e-5, steps=6000, batch_data=2048, batch_pde=1024, batch_bc=512, pde_every=4, clip=10.0,
    lam_data=1.0, lam_pde=0.0, lam_bc=1.0, lam_diff=0.0,
    pde_norm="vol", pde_floor=1e-4, huber_delta=1.0, wvega_c=3e-4,
    causal_eps=0.0, causal_bins=8, curriculum=False, warm_frac=0.0, anneal_frac=0.0, colloc="box", pool=200_000,
    n_data=None, eval_every=2000,
    labels_npz=None, ckpt_dir=None, tab_dir=None, lam_sens=0.0,
)


def progress(name: str, done: int, total: int) -> None:
    PROG.mkdir(parents=True, exist_ok=True)
    tmp = PROG / f".pinn2_{name}.tmp"
    tmp.write_text(json.dumps({"done": int(done), "total": int(total)}))
    tmp.replace(PROG / f"pinn2_{name}.json")


def scarce_subset(n_rows: int, seed: int, n_total: int, n_x_per: int = 8) -> np.ndarray:
    """Row indices of a labelled subset of exactly n_rows rows: ceil(n_rows / n_x_per) distinct (parameter, state, tau) combinations chosen at random
    (seed-dependent), all their n_x_per strikes, truncated to n_rows.  Rows of one combination stay together, as in the full data set."""
    n_comb = n_total // n_x_per
    k = min(n_comb, -(-n_rows // n_x_per))
    pick = np.random.default_rng(910_000 + seed).choice(n_comb, k, replace=False)
    idx = (pick[:, None] * n_x_per + np.arange(n_x_per)[None, :]).reshape(-1)
    return idx[:n_rows]


def sample_colloc(n: int, dom: dict, rng, kind: str) -> dict:
    """PDE collocation points.  'box' = the training distribution of results/pinn.  'near' = where the data matter: 75% near the money
    (x ~ N(0, 1.2 Black sd), clipped) and log-uniform in maturity (many short ones), 25% from the box so the corners are still covered."""
    if kind == "box":
        return D.sample_inputs(n, dom, rng)
    n_near = int(0.75 * n)
    theta, v1, v2 = D.sample_params(n_near, dom, rng, 0.5)
    tau = np.exp(rng.uniform(np.log(dom.get("tau_lo", D.TAU_MIN)), np.log(dom.get("tau_hi", D.TAU_MAX)), n_near))
    sd = np.sqrt(D.total_variance(theta, v1, v2, tau))
    xm = dom.get("x_max", D.X_MAX)
    x = np.clip(rng.normal(0.0, 1.2, n_near) * sd, -xm, xm)
    a = {"x": x, "v1": v1, "v2": v2, "tau": tau, "theta": theta}
    b = D.sample_inputs(n - n_near, dom, rng)
    return {k: np.concatenate([a[k], b[k]]) for k in a}


def pde_point_loss(model, b, o):
    """Per-point squared normalised PDE residual (volatility points^2) for a batch of collocation points, by the chosen normalisation."""
    nr, res, d = PDE.normalised_residual(model, b["x"], b["v1"], b["v2"], b["tau"], b["theta"], o["pde_floor"])
    kind = o["pde_norm"]
    if kind == "vol":
        return nr ** 2
    if kind == "huber":
        a = nr.abs(); dl = o["huber_delta"]
        return torch.where(a < dl, a ** 2, dl * (2 * a - dl))
    vs = PDE.vega_scale(b["x"], b["v1"], b["v2"], b["tau"], b["theta"], o["pde_floor"])
    if kind == "wvega":
        return nr ** 2 * (vs / (vs + o["wvega_c"]))
    if kind == "rel":
        t = PDE.rhs_terms(d, b["v1"], b["v2"], b["theta"])
        s = b["tau"] * (d["ut"].abs() + sum(v.abs() for v in t.values()))
        return (100.0 * b["tau"] * res / (s + vs)) ** 2
    raise ValueError(kind)


def train2(name: str, cfg: dict, dom: dict, seed: int = 0, opts: dict | None = None, device: str | None = None, val: dict | None = None,
           verbose: bool = True, save: bool = False) -> dict:
    o = dict(DEFAULTS); o.update(opts or {})
    device = device or cfg["device"]
    torch.set_num_threads(cfg.get("threads", 2))
    torch.manual_seed(seed); rng = np.random.default_rng(20_000 + seed)
    steps = int(o["steps"])
    use_pde = o["lam_pde"] > 0
    use_diff = o["lam_diff"] > 0
    use_sens = o["lam_sens"] > 0
    netdom = D.net_domain(dom)
    net_cfg = {k: o[k] for k in NET_KEYS}
    # macOS 27.0.1 + torch MPS: with the big label tables resident on the GPU, training dies after a few thousand steps (kIOGPUCommandBufferCallbackErrorOutOfMemory, silent NaN/0 losses).
    # DH_DATA_CPU=1 keeps the label/collocation tables in CPU memory and moves only each batch to the device (default off = the original behaviour; the random batch sequence differs).
    dstore = "cpu" if os.environ.get("DH_DATA_CPU") == "1" else device
    model = DHNet2(netdom, **net_cfg).to(device)
    if o.get("init_ckpt"):                  # optional warm start from a saved checkpoint (polish runs); default off
        model.load_state_dict(torch.load(o["init_ckpt"], map_location=device)["state"])
    params = list(model.parameters())
    opt = torch.optim.Adam(params, lr=o["lr"])
    ema = None
    if o.get("ema_decay"):                  # optional weight averaging (default off): a running average of the weights, scored next to the raw weights at the end
        import copy
        ema = copy.deepcopy(model)
        for p_ in ema.parameters():
            p_.requires_grad_(False)
    # ---- labelled data (a random labelled subset in the scarce regime)
    dd = None
    if o["lam_data"] > 0:
        if o.get("labels_npz"):          # a prepared label set with its derivative labels (dh2/pinn2/wide.py); default (None) = the paths below
            z = np.load(o["labels_npz"])
            full = {k: z[k].astype(np.float64) for k in z.files}
        elif o.get("big_labels"):          # 4,000,000-row set (original 1M first), built by gen_big_labels.py + combine_big_labels.py; default (off) = the original path below
            z = np.load(ROOT / "data" / "cache" / "pinn2" / "train_big.npz")
            full = {k: z[k].astype(np.float64) for k in z.files}
        else:
            full = TR.labelled(cfg, dom, "train")
            if use_diff:
                dl = LB.train_derivative_labels(cfg, dom)
                full = dict(full); full.update(dl)
        n_total = len(full["x"])
        n_data = int(o["n_data"] or n_total)
        sub = np.arange(n_total) if n_data >= n_total else scarce_subset(n_data, seed, n_total)
        keys = ["x", "v1", "v2", "tau", "theta", "u", "vega"] + (["ux", "u1", "u2"] if use_diff else []) + (["uth"] if use_sens else [])
        dd = {k: torch.tensor(np.asarray(full[k])[sub], dtype=torch.float32, device=dstore) for k in keys}
        n_data = len(sub)
        if use_diff:
            with torch.no_grad():
                w = MD.total_variance(dd["x"], dd["v1"], dd["v2"], dd["tau"], dd["theta"])
                sd = torch.sqrt(w.clamp_min(1e-10))
                dd["sx"] = dd["vega"] / sd
                dd["sv"] = dd["vega"] * torch.sqrt(dd["tau"]) / (2 * sd)
        if use_sens:
            th_w = torch.tensor(np.asarray(netdom["theta_hi"]) - np.asarray(netdom["theta_lo"]), dtype=torch.float32, device=dstore)
            dd["sth"] = dd["vega"][:, None] / (0.05 * th_w[None, :])
        B_d = min(o["batch_data"], n_data)
        del full
    else:
        n_data = 0
        B_d = 0
    if use_pde:
        pool = sample_colloc(o["pool"], dom, rng, o["colloc"])
        order = np.argsort(pool["tau"])
        pp = {k: torch.tensor(np.asarray(pool[k])[order], dtype=torch.float32, device=dstore) for k in ("x", "v1", "v2", "tau", "theta")}
        n_pool = len(order)
        tau_sorted = pp["tau"].cpu().numpy()
    bc = TR.to_t(TR._bc_inputs(50_000, dom, rng), ["x", "v1", "v2", "tau", "theta"], device)
    if val is None:
        val = TR.labelled(cfg, dom, "val")
    hist = []; last = {}
    t0 = time.time()

    def lr_at(s):
        c = 0.5 * (1 + math.cos(math.pi * s / steps))
        return o["lr_end"] + (o["lr"] - o["lr_end"]) * c

    def ramp(s):
        w0 = o["warm_frac"] * steps
        if s < w0:
            return 0.0
        if o["anneal_frac"] <= 0:
            return 1.0
        return min(1.0, (s - w0) / (o["anneal_frac"] * steps))

    def monitor(m=None):
        u = TR.predict(model if m is None else m, val, device)
        err, mask = TR.iv_errors(u, val)
        return TR.summarise(err, mask)

    for step in range(steps):
        for g in opt.param_groups:
            g["lr"] = lr_at(step)
        L = {}
        if dd is not None:
            idx = torch.randint(0, n_data, (B_d,), device=dstore)
            b = {k: v[idx].to(device) for k, v in dd.items()}
            if use_sens:                                          # structural sensitivities (the ablation); with use_diff also the first-order labels
                th = b["theta"].clone().requires_grad_(True)
                x = b["x"].clone().requires_grad_(use_diff); v1 = b["v1"].clone().requires_grad_(use_diff); v2 = b["v2"].clone().requires_grad_(use_diff)
                u = model(x, v1, v2, b["tau"], th)
                gs = torch.autograd.grad(u.sum(), ((x, v1, v2) if use_diff else ()) + (th,), create_graph=True)
                L["sens"] = (((gs[-1] - b["uth"]) / b["sth"]) ** 2).mean()
                if use_diff:
                    zx, z1, z2 = (gs[0] - b["ux"]) / b["sx"], (gs[1] - b["u1"]) / b["sv"], (gs[2] - b["u2"]) / b["sv"]
                    L["diff"] = (zx ** 2 + z1 ** 2 + z2 ** 2).mean() / 3.0
            elif use_diff:
                x = b["x"].clone().requires_grad_(True); v1 = b["v1"].clone().requires_grad_(True); v2 = b["v2"].clone().requires_grad_(True)
                u = model(x, v1, v2, b["tau"], b["theta"])
                gx, g1, g2 = torch.autograd.grad(u.sum(), (x, v1, v2), create_graph=True)
                zx, z1, z2 = (gx - b["ux"]) / b["sx"], (g1 - b["u1"]) / b["sv"], (g2 - b["u2"]) / b["sv"]
                dw = o.get("diff_w") or (1.0, 1.0, 1.0)          # optional weights of the u_x / u_v1 / u_v2 terms (default 1,1,1 = the original loss)
                dh = o.get("diff_huber") or 0.0                  # optional Huber threshold (in the scaled units) on the derivative residuals; 0 = squared error (original)
                sq = (lambda z: 2.0 * torch.nn.functional.huber_loss(z, torch.zeros_like(z), reduction="none", delta=dh)) if dh > 0 else (lambda z: z ** 2)
                L["diff"] = (dw[0] * sq(zx) + dw[1] * sq(z1) + dw[2] * sq(z2)).mean() / float(sum(dw))
            else:
                u = model(b["x"], b["v1"], b["v2"], b["tau"], b["theta"])
            L["data"] = (((u - b["u"]) / b["vega"]) ** 2).mean()
        r = ramp(step) if use_pde else 0.0
        if use_pde and r > 0 and step % o["pde_every"] == 0:
            if o["curriculum"]:
                cap = 0.05 + (dom.get("tau_hi", D.TAU_MAX) - 0.05) * min(1.0, step / (0.6 * steps))
                n_act = max(2048, int(np.searchsorted(tau_sorted, cap)))
            else:
                n_act = n_pool
            ip = torch.randint(0, n_act, (o["batch_pde"],), device=dstore)
            bp = {k: v[ip].to(device) for k, v in pp.items()}
            per = pde_point_loss(model, bp, o)
            if o["causal_eps"] > 0:
                order_b = torch.argsort(bp["tau"])
                nb = o["causal_bins"]
                Lb = per[order_b][: (len(per) // nb) * nb].view(nb, -1).mean(1)
                wts = torch.exp(-o["causal_eps"] * (torch.cumsum(Lb, 0) - Lb)).detach()
                L["pde"] = (wts * Lb).mean()
            else:
                L["pde"] = per.mean()
        ib = torch.randint(0, len(bc["x"]), (o["batch_bc"],), device=device)
        bb = {k: v[ib] for k, v in bc.items()}
        c = model.correction(bb["x"], bb["v1"], bb["v2"], bb["tau"], bb["theta"])
        sc = torch.where(bb["v1"] > 10.0, torch.full_like(c, 1e-3), torch.full_like(c, 2e-5))
        L["bc"] = ((c / sc) ** 2).mean()
        lam = {"data": o["lam_data"], "diff": o["lam_diff"], "pde": o["lam_pde"] * r, "bc": o["lam_bc"], "sens": o["lam_sens"]}
        total = sum(lam[k] * L[k] for k in L)
        opt.zero_grad(set_to_none=True)
        total.backward()
        torch.nn.utils.clip_grad_norm_(params, o["clip"])
        opt.step()
        if ema is not None:
            with torch.no_grad():
                for pe_, p_ in zip(ema.parameters(), model.parameters()):
                    pe_.lerp_(p_, 1.0 - o["ema_decay"])
        last.update({k: v.detach() for k, v in L.items()})
        if (step + 1) % 50 == 0 or step == steps - 1:
            progress(name, step + 1, steps)
        if (step + 1) % o["eval_every"] == 0 or step == steps - 1:
            s = monitor()
            hist.append({"step": step + 1, "time_s": time.time() - t0, **{f"L_{k}": float(v) for k, v in last.items()},
                         **{f"val_iv_{k}": v for k, v in s.items()}})
            if verbose:
                print(f"[{name}] {step + 1}/{steps} {time.time() - t0:.0f}s " + " ".join(f"{k}={float(v):.2e}" for k, v in last.items())
                      + f" | dev IV mean {s.get('mean', float('nan')):.4f} p95 {s.get('p95', float('nan')):.4f}", flush=True)
    wall = time.time() - t0
    final = monitor()
    model_raw = model
    info_extra = {}
    if ema is not None:                      # with ema_decay set, the AVERAGED weights are the returned/saved model; the raw weights' error is kept in info['dev_iv_raw']
        info_extra = {"dev_iv_raw": final}
        final = monitor(ema)
        model = ema
    info = {"name": name, "seed": seed, "n_data": n_data, "steps": steps, "wall_s": wall, "device": device, "dev_iv": final, "opts": {k: o[k] for k in o},
            "params": MD.count_params(model), **info_extra}
    if save:
        ck_dir, tab_dir = Path(o["ckpt_dir"] or CKPT), Path(o["tab_dir"] or TAB)
        ck_dir.mkdir(parents=True, exist_ok=True); tab_dir.mkdir(parents=True, exist_ok=True)
        torch.save({"state": {k: v.cpu() for k, v in model.state_dict().items()}, "net_cfg": net_cfg, "domain": netdom, "info": info}, ck_dir / f"{name}.pt")
        keys = sorted({k for r_ in hist for k in r_})
        with open(tab_dir / f"train_{name}.csv", "w", newline="") as fh:
            w_ = csv.DictWriter(fh, fieldnames=keys); w_.writeheader(); [w_.writerow(r_) for r_ in hist]
    progress(name, steps, steps)
    return {"model": model, "info": info, "hist": hist, "model_raw": model_raw}
