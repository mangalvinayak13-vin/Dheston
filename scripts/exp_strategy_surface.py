"""Strategy surface + honest optimisation (EXPLORATORY): final equity as a function of the starting pot size and the share of each winning day's profit banked.

    python3 scripts/exp_strategy_surface.py   # results/trading_reality_check/strategy_surface.{csv,json,html}

Rule fixed BEFORE running: the two settings (starting pot, % banked) are chosen on the DEVELOPMENT days only (before 2022-01-01, 1250 days) as the pair with the highest final
equity on Rs 1,00,000 subject to (a) no ruin, (b) max drawdown no worse than -30%, (c) the pot never above 25% of total equity.  The chosen pair is then scored ONCE on the test days
(2022 onwards, 1151 days).  The whole grid is shown for both periods; nothing else is tuned.  Same signal, 2% cost per side, same-close entry, same top-up rule as exp_reserve_rule.run_bank.
Notional stake: ignores margin, lot sizes, tax and slippage beyond the cost.
A ruined account stops at the ruin day and its final equity is set to zero (account closed): without that the plot depended on WHEN each setting happened to be ruined (large pots were ruined in the first months and
stopped with leftover cash, small pots survived until 2019), which made the development surface U-shaped (equity_at_stop_raw keeps the raw number)."""
import json
import pickle

import numpy as np
import pandas as pd

from exp_reserve_rule import run_bank
from exp_stake_table import COST, OUT, RES

POTS = tuple(1_000 * k for k in range(0, 101))      # starting pot 0..100% of the Rs 1,00,000 capital, 1% steps
BANKS = tuple(range(0, 101))                         # share of each winning day's profit banked, 0..100%, 1% steps
DD_LIMIT, SHARE_LIMIT = -30.0, 25.0


def returns(period):
    df = pickle.load(open(RES / "trades_dhj_main_top20.pkl", "rb"))
    df["day"] = pd.to_datetime(df["day"])
    thr = json.load(open(RES / "trade_test_dhj_main_top20.json"))["rich_cheap_edge / plain"]["threshold_vol_points"]
    d = df[df.day < "2022-01-01"] if period == "dev" else df[df.day >= "2022-01-01"]
    t = d[np.abs(d.rich_cheap_edge) >= thr].copy()
    t["net"] = np.sign(t.rich_cheap_edge) * (t.p1 - t.p0) - COST * (t.p0 + t.p1)
    g = t.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
    return (g.net / g.prem).reindex(pd.DatetimeIndex(sorted(d.day.unique()))).fillna(0.0)


if __name__ == "__main__":
    rows = []
    for period in ("dev", "test"):
        r = returns(period)
        for p in POTS:
            for b in BANKS:
                o = run_bank(r, p, b / 100)
                rows.append({"period": period, "pot": p, "bank_pct": b, "final_equity": 0.0 if o["ruin_day"] else o["final_total_equity"], "equity_at_stop_raw": o["final_total_equity"], "max_drawdown_pct": o["max_drawdown_pct"],
                             "max_pot_share_pct": o["max_pot_share_of_equity_pct"], "ruined": o["ruin_day"] != "", "ruin_day": o["ruin_day"]})
    t = pd.DataFrame(rows)
    t["feasible"] = (~t.ruined) & (t.max_drawdown_pct >= DD_LIMIT) & (t.max_pot_share_pct <= SHARE_LIMIT)
    t.to_csv(OUT / "strategy_surface.csv", index=False)
    dev = t[(t.period == "dev") & t.feasible]
    best = dev.sort_values("final_equity", ascending=False).iloc[0] if len(dev) else None
    chosen = None
    if best is not None:
        te = t[(t.period == "test") & (t.pot == best.pot) & (t.bank_pct == best.bank_pct)].iloc[0]
        chosen = {"pot": int(best.pot), "bank_pct": int(best.bank_pct), "dev_final_equity": float(best.final_equity), "dev_max_drawdown_pct": float(best.max_drawdown_pct),
                  "test_final_equity": float(te.final_equity), "test_max_drawdown_pct": float(te.max_drawdown_pct), "test_ruined": bool(te.ruined),
                  "test_max_pot_share_pct": float(te.max_pot_share_pct)}
    # reference points on the test period: the plain fixed-stake strategy (Rs 5,000 a day, nothing banked or compounded) for comparison
    json.dump({"chosen": chosen, "n_dev_feasible": int(len(dev)), "n_grid": int(len(POTS) * len(BANKS)), "pots": POTS, "banks": BANKS}, open(OUT / "strategy_surface.json", "w"), indent=1)
    print("feasible dev cells:", len(dev), "of", len(POTS) * len(BANKS))
    print("chosen on dev:", chosen)

    # --- interactive 3D page (plotly.js v2.35.2 saved next to the page as plotly.min.js, MIT licence); two surfaces (development, test), chosen point marked, auto-rotate toggle ---
    def grid(period):
        s = t[t.period == period]
        z = [[float(np.sign(r_.final_equity) * np.log10(1.0 + abs(r_.final_equity))) for r_ in s[s.pot == p].sort_values("bank_pct").itertuples()] for p in POTS]
        txt = [[f"pot {r_.pot / 1000:.0f}% of capital, {r_.bank_pct}% banked<br>final equity Rs {r_.final_equity:,.0f}" + (f"<br>RUINED {r_.ruin_day}" if r_.ruined else "") + f"<br>max drawdown {r_.max_drawdown_pct:.0f}%<br>largest pot {r_.max_pot_share_pct:.0f}% of equity"
                for r_ in s[s.pot == p].sort_values("bank_pct").itertuples()] for p in POTS]
        return z, txt
    zd, td = grid("dev"); zt, tt = grid("test")
    pts = []
    if chosen:
        for period, key in (("dev", "dev_final_equity"), ("test", "test_final_equity")):
            pts.append({"period": period, "x": chosen["bank_pct"], "y": chosen["pot"], "z": float(np.sign(chosen[key]) * np.log10(1.0 + abs(chosen[key])))})
    html = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Strategy surface</title><script src="plotly.min.js"></script>
<style>:root{--bg:#fff;--fg:#1a1a1a;--mut:#666}@media(prefers-color-scheme:dark){:root{--bg:#14161a;--fg:#e8e8e8;--mut:#9aa}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;padding:16px}h1{font-size:1.25rem;margin:0 0 4px}p{color:var(--mut);margin:4px 0 10px;max-width:70ch}
.bar{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}button{padding:6px 12px;border:1px solid var(--mut);background:transparent;color:var(--fg);border-radius:6px;cursor:pointer;font:inherit}
button.on{background:var(--fg);color:var(--bg)}#plot{width:100%;height:min(72vh,640px)}</style></head><body>
<h1>Final equity against starting pot and share of profit banked</h1>
<p>Rs 1 lakh, baseline same-close signal on NIFTY options, 2% cost each side. Height = signed log10 of final total equity (Rs), so the surface is continuous: values at or below zero mark ruin (the reserve was exhausted, so equity was about zero or negative). Both axes run 0 to 100% in 1% steps. Drag to rotate.
Dark marker = the pair chosen on the development years (before 2022) by a rule fixed beforehand; the test years are scored once.</p>
<div class="bar"><button id="b-dev">Development 2017-21</button><button id="b-test" class="on">Test 2022-26</button><button id="b-spin">Auto-rotate</button></div>
<div id="plot"></div><p id="note"></p>
<p style="font-size:12px">Exploratory, post-hoc sweep over a fixed grid; all values shown, none selected except by the stated rule. Notional stake: ignores margin, lot sizes, tax and slippage beyond the 2% cost. Not a validated strategy.</p>
<script>
const POTS=__POTS__.map(v=>v/1000),BANKS=__BANKS__,D={dev:{z:__ZD__,t:__TD__},test:{z:__ZT__,t:__TT__}},PTS=__PTS__,CH=__CH__;
let cur='test',spin=false,ang=0;
function draw(){const s=D[cur],p=PTS.find(q=>q.period===cur);
const tr=[{type:'surface',x:BANKS,y:POTS,z:s.z,text:s.t,hoverinfo:'text',colorscale:'Viridis',showscale:true,colorbar:{title:'signed log10 equity'},connectgaps:false}];
if(p&&p.z!==null)tr.push({type:'scatter3d',mode:'markers',x:[p.x],y:[p.y],z:[p.z],marker:{size:7,color:'#111',symbol:'diamond'},name:'chosen on development',hoverinfo:'name'});
const ax=(t)=>({title:t,gridcolor:'#8884'});
Plotly.react('plot',tr,{margin:{l:0,r:0,t:0,b:0},paper_bgcolor:'rgba(0,0,0,0)',font:{color:getComputedStyle(document.body).color},
scene:{xaxis:ax('% of profit banked'),yaxis:ax('starting pot (% of Rs 1 lakh)'),zaxis:ax('signed log10 of final equity (Rs); below 0 = ruined'),camera:{eye:{x:1.6,y:-1.6,z:.9}}}},{responsive:true});
document.getElementById('b-dev').className=cur==='dev'?'on':'';document.getElementById('b-test').className=cur==='test'?'on':'';
document.getElementById('note').textContent=CH?((CH.pot===0?'The development rule chose a pot of zero: do not trade, because every real setting lost money on the development years. ':'')+'Chosen on development: starting pot Rs '+CH.pot.toLocaleString('en-IN')+', '+CH.bank_pct+'% banked. Development final equity Rs '+Math.round(CH.dev_final_equity).toLocaleString('en-IN')+
 ' (max drawdown '+CH.dev_max_drawdown_pct.toFixed(0)+'%). On the test years: '+(CH.test_ruined?'ruined.':'Rs '+Math.round(CH.test_final_equity).toLocaleString('en-IN')+', max drawdown '+CH.test_max_drawdown_pct.toFixed(0)+'%.')):'No development setting met the safety limits.';}
document.getElementById('b-dev').onclick=()=>{cur='dev';draw()};document.getElementById('b-test').onclick=()=>{cur='test';draw()};
document.getElementById('b-spin').onclick=function(){spin=!spin;this.className=spin?'on':'';if(spin)tick()};
function tick(){if(!spin)return;ang+=0.012;Plotly.relayout('plot',{'scene.camera.eye':{x:2.1*Math.cos(ang),y:2.1*Math.sin(ang),z:.9}});requestAnimationFrame(tick)}
draw();
</script></body></html>"""
    for k, v in {"__POTS__": json.dumps(POTS), "__BANKS__": json.dumps(BANKS), "__ZD__": json.dumps(zd), "__TD__": json.dumps(td), "__ZT__": json.dumps(zt), "__TT__": json.dumps(tt),
                 "__PTS__": json.dumps(pts), "__CH__": json.dumps(chosen)}.items():
        html = html.replace(k, v)
    (OUT / "strategy_surface.html").write_text(html)
    print("wrote strategy_surface.html")
