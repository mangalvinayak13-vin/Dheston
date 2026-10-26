"""Sweep of the share of each winning day's profit banked into the reserve (DESCRIPTIVE, post-hoc, one pass): final equity vs % banked.
    python3 scripts/exp_bank_sweep.py   # results/trading_reality_check/bank_sweep.{csv,png}
Same signal, days, costs and top-up rule as exp_reserve_rule.run_bank; start pot Rs 5,000 of Rs 1,00,000. Ignores margin, lots, tax, slippage beyond the 2% cost."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from exp_reserve_rule import run_bank
from exp_stake_table import OUT, daily_returns

if __name__ == "__main__":
    r = daily_returns()
    t = pd.DataFrame([run_bank(r, 5000, f / 100) for f in range(0, 101)])
    t.to_csv(OUT / "bank_sweep.csv", index=False)
    import numpy as np
    eq = t.final_total_equity.where(t.ruin_day == "", 0.0)   # a ruined account counts as zero (account closed)
    z = np.sign(eq) * np.log10(1.0 + eq.abs())
    fig, ax = plt.subplots(figsize=(9, 5), dpi=130)
    ax.plot(t.bank_frac_pct, z, "-", color="#1f77b4", lw=2, label="final equity (signed log10, Rs)")
    ax.axhline(0, color="#d62728", ls="--", lw=1); ax.text(1, 0.35, "on this line: ruined (reserve exhausted; account counted as zero)", color="#d62728", fontsize=8)
    ax.axhline(np.log10(1e5 + 1), color="grey", ls="--", lw=1); ax.text(1, np.log10(1e5) + 0.35, "start: Rs 1 lakh", color="grey", fontsize=8)
    ax.set_xlabel("share of each winning day's profit banked into the reserve (%)"); ax.set_ylabel("signed log10 of final total equity (Rs)")
    ax.set_title("Banking more of the profit: final equity, Rs 1 lakh, test days 2022-26 (start pot Rs 5,000)", fontsize=10)
    ax.grid(alpha=.3); ax.legend(loc="upper right")
    fig.text(0.01, 0.01, "Exploratory, post-hoc sweep over a fixed grid (1% steps); all values shown. Notional stake: ignores margin, lot sizes, tax, slippage beyond the 2% cost.", fontsize=7, color="grey")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT / "bank_sweep.png")
    print(t[["bank_frac_pct", "final_total_equity", "max_drawdown_pct", "ruin_day"]].round(0).to_string(index=False))
