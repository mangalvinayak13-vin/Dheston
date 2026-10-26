"""Network of work package B2: the `DHNet` of dh2/pinn plus one extra parametrisation.

param = 'price' (default, identical to dh2/pinn):  u = u_BS(x, w) + g NN
param = 'iv'   : u = u_BS(x, w * exp(s * NN)),  i.e. the network predicts a LOG total-variance correction and the price is a Black price at the corrected
                 total variance.  Consequences by construction: the price is always inside the Black no-arbitrage range (0 <= u, u >= intrinsic,
                 u <= e^x), the correction acts directly in implied-variance space (an error eps in the correction is an IV error of eps/2 relative), and
                 u(x, v, 0) = max(e^x - 1, 0) holds exactly because w -> 0 at tau = 0 (bs_unit returns the payoff there).  It does NOT make the price convex in
                 the strike by itself (that would need an input-convex or SVI-type structure, which was not built).
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import model as MD  # noqa: E402
from dh2.pinn.surrogate import Surrogate  # noqa: E402


class DHNet2(MD.DHNet):
    def __init__(self, domain: dict, width: int = 256, depth: int = 5, act: str = "silu", g: str = "vegat", out_scale: float = 0.05,
                 param: str = "price", iv_scale: float = 1.0):
        super().__init__(domain, width=width, depth=depth, act=act, g=g, out_scale=out_scale)
        self.param = param
        self.iv_scale = iv_scale
        self.cfg.update(param=param, iv_scale=iv_scale)

    def forward(self, x, v1, v2, tau, th):
        if self.param == "price":
            return super().forward(x, v1, v2, tau, th)
        w = MD.total_variance(x, v1, v2, tau, th)
        nn_out = self.net(self.features(x, v1, v2, tau, th, w)).squeeze(-1)
        return MD.bs_unit(x, w * torch.exp(self.iv_scale * torch.tanh(nn_out)), tau)

    def correction(self, x, v1, v2, tau, th):
        """u - u_BS(x, w): what the network adds to the Black price (used by the wing/large-variance asymptotic penalty)."""
        if self.param == "price":
            return super().correction(x, v1, v2, tau, th)
        w = MD.total_variance(x, v1, v2, tau, th)
        return self.forward(x, v1, v2, tau, th) - MD.bs_unit(x, w, tau)


def build(domain: dict, cfg: dict) -> DHNet2:
    return DHNet2(domain, **cfg)


def load_surrogate(path, device: str = "cpu") -> Surrogate:
    """Load any checkpoint of dh2/pinn or dh2/pinn2 as a Surrogate (inference API of dh2/pinn)."""
    ck = torch.load(Path(path), map_location="cpu", weights_only=False)
    m = DHNet2(ck["domain"], **ck["net_cfg"])
    m.load_state_dict(ck["state"])
    return Surrogate(m, ck["domain"], ck.get("info"), device)
