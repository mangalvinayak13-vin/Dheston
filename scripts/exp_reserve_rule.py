"""Cash-reserve rule (DESCRIPTIVE, user's proposal, one pass, nothing tuned): baseline same-close signal on Rs 1,00,000, test days 2022 onwards.

    python3 scripts/exp_reserve_rule.py     # results/trading_reality_check/reserve_rule.{csv,md}

Rule: a trading pot starts at BASE (Rs 5,000); the rest of the capital is a cash reserve that earns nothing and is touched ONLY when the pot falls below BASE
(it is then topped back up to BASE from the reserve).  Every day the whole pot is staked (so all profit earned is traded).  Daily return on the stake as in
scripts/exp_stake_table.py (2% cost per side, no trade = 0).  Ruin = the reserve cannot cover a top-up.  Ignores margin, lot sizes, tax and slippage beyond the cost."""
import numpy as np
import pandas as pd

from exp_stake_table import CAP, OUT, daily_returns


def run_bank(r, base, bank_frac=0.5):
    """Every winning day, bank_frac of that day's profit moves from the pot to the reserve; the reserve tops the pot up to BASE after a loss (post-hoc variant, exploratory)."""
    pot, reserve, topups, peak, mdd, maxshare, ruin, banked = base, CAP - base, 0.0, CAP, 0.0, 0.0, None, 0.0
    for d, x in r.items():
        gain = pot * x
        pot += gain
        if gain > 0:
            pot -= bank_frac * gain; reserve += bank_frac * gain; banked += bank_frac * gain
        if pot < base:
            draw = base - pot
            if draw > reserve:
                ruin = d; reserve -= draw; pot = base; break
            reserve -= draw; topups += draw; pot = base
        eq = pot + reserve
        peak = max(peak, eq); mdd = min(mdd, eq / peak - 1); maxshare = max(maxshare, pot / eq)
    eq = pot + reserve
    return {"base_stake_rs": base, "bank_frac_pct": int(round(bank_frac * 100)), "final_total_equity": eq, "profit": eq - CAP, "final_pot": pot, "reserve_left": reserve,
            "max_pot_share_of_equity_pct": maxshare * 100, "max_drawdown_pct": mdd * 100, "ruin_day": "" if ruin is None else str(ruin)[:10]}


def run(r, base, cap_share=None):
    """cap_share: if set, the pot never exceeds this share of total equity; profit above it is banked in the reserve (post-hoc variant, exploratory)."""
    pot, reserve, topups, peak, mdd, maxshare, ruin = base, CAP - base, 0.0, CAP, 0.0, 0.0, None
    for d, x in r.items():
        pot += pot * x
        if pot < base:
            draw = base - pot
            if draw > reserve:
                ruin = d; reserve -= draw; pot = base + 0; break
            reserve -= draw; topups += draw; pot = base
        eq = pot + reserve
        if cap_share is not None and pot > cap_share * eq:
            moved = pot - cap_share * eq
            pot -= moved; reserve += moved
        peak = max(peak, eq); mdd = min(mdd, eq / peak - 1)
        maxshare = max(maxshare, pot / eq)
    eq = pot + reserve
    return {"base_stake_rs": base, "cap_share_pct": "none" if cap_share is None else int(round(cap_share * 100)), "final_total_equity": eq, "profit": eq - CAP, "final_pot": pot, "reserve_left": reserve, "reserve_drawn_total": topups,
            "max_pot_share_of_equity_pct": maxshare * 100, "max_drawdown_pct": mdd * 100, "ruin_day": "" if ruin is None else str(ruin)[:10]}


if __name__ == "__main__":
    r = daily_returns()
    t = pd.DataFrame([run(r, b, c) for c in (None, 0.25, 0.10, 0.05) for b in (5_000, 10_000)])
    t.to_csv(OUT / "reserve_rule.csv", index=False)
    L = [f"# Cash-reserve rule on Rs 1,00,000 ({len(r)} test days 2022-26): trade the pot, reinvest all profit, touch the reserve only to top the pot back up", "",
         "| Starting pot | Pot cap (% of equity) | Final total equity | Profit | Final pot | Reserve left | Reserve drawn in total | Largest pot (% of equity) | Max drawdown | Ruin |", "|---|---|---|---|---|---|---|---|---|---|"]
    for _, a in t.iterrows():
        L.append(f"| Rs {a.base_stake_rs:,.0f} | {a.cap_share_pct}{'' if a.cap_share_pct == 'none' else '%'} | Rs {a.final_total_equity:,.0f} | Rs {a.profit:,.0f} | Rs {a.final_pot:,.0f} | Rs {a.reserve_left:,.0f} | Rs {a.reserve_drawn_total:,.0f} | "
                 f"{a.max_pot_share_of_equity_pct:.0f}% | {a.max_drawdown_pct:.0f}% | {a.ruin_day or 'no'} |")
    L += ["", "Uncapped, the pot compounds until it is a large share of the equity (or more than the whole account), and the first big losing day ruins the account.",
          "The capped rows are a post-hoc variant: profit above the cap is banked in the reserve. Stake sizes of the uncapped scale are not feasible in practice (margin, lot sizes, market depth).",
          "Descriptive, one pass over the already-reported test days, nothing tuned (the caps shown are all the caps tried)."]
    (OUT / "reserve_rule.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
