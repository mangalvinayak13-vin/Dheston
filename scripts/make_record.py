"""Double Heston 2.0 record: hours given, every test and check, and all the computing done, generated from the real files.

    python3 scripts/make_record.py          # writes results/record/index.html, compute_ledger.csv, tests_ledger.csv, checks_ledger.csv, overnight_log.txt, record.json

Re-run it at any time; nothing is typed in by hand except the short descriptions of what each check tests. Numbers are read from the tables and JSON files named next to
them. A section whose source is missing shows 'not available' instead of failing. The page is self-contained (no external libraries) and is NOT deployed anywhere.
"""
import ast
import csv
import html
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "results"
TAB = RES / "pinn2" / "tables"
OUT = RES / "record"
OUT.mkdir(parents=True, exist_ok=True)
H = html.escape
errors = []


def safe(fn, default=None):
    try:
        return fn()
    except Exception as e:  # keep the page building; the error is listed at the bottom
        errors.append(f"{getattr(fn, '__name__', 'section')}: {type(e).__name__}: {e}")
        return default


def fmt_h(sec):
    return f"{sec / 3600:,.1f}"


# ------------------------------------------------------------------ hours
def hours():
    t0 = os.stat(HERE / "docs/PLAN.md").st_birthtime
    now = time.time()
    w0 = datetime(2026, 10, 9, 0, 0).timestamp()          # start of the window the user gave (5 days assumed from Fri 9 Oct), later extended to Sat 17 Oct
    return {"start": datetime.fromtimestamp(t0).strftime("%a %d %b %Y %H:%M"), "now": datetime.fromtimestamp(now).strftime("%a %d %b %Y %H:%M"),
            "elapsed_h": (now - t0) / 3600, "elapsed_days": (now - t0) / 86400, "window_days": (now - w0) / 86400}


# ------------------------------------------------------------------ compute ledger
def compute_ledger():
    rows = []

    def add(group, what, runs, steps_each, wall_s_total, src, note=""):
        rows.append({"group": group, "what": what, "runs": int(runs), "optimiser_steps": int(runs * steps_each) if steps_each else 0, "run_time_h": wall_s_total / 3600,
                     "source": src, "note": note})

    p1 = pd.read_csv(TAB / "probes.csv")
    add("B2 tuning", "Round 1 probes (6,000 steps, 1 seed)", len(p1), 6000, p1.wall_s.sum(), "results/pinn2/tables/probes.csv")
    p2 = pd.read_csv(TAB / "probes2.csv")
    for tag, label in (("R2_", "Round 2 probes (12,000 steps, 2 seeds each)"), ("R3_", "Round 3 probes, equal tuning axes (12,000 steps, 2 seeds)"),
                       ("R4_", "Round 4 probes, hybrid (12,000 steps, 2 seeds)"), ("R5_", "Round 5 probes, hybrid tuning (12,000 steps, 2 seeds)")):
        d = p2[p2.name.str.startswith(tag)]
        if len(d):
            add("B2 tuning", label, 2 * len(d), 12000, 2 * d.wall_s.sum(), "results/pinn2/tables/probes2.csv", "wall_s in the table is the mean of the two seeds")
    m1 = pd.read_csv(TAB / "m1_runs.csv")
    m1 = m1[~m1.method.isin(["old_ann", "old_pinn"])]
    first = m1[~m1.method.str.contains("_r3|_r5")]
    r3 = m1[m1.method.str.contains("_r3|_r5")]
    add("B2 finals", "First finals M1: ANN, differential ANN, old PINN, new PINN (30,000 steps x 3 seeds)", len(first), 30000, first.wall_s.sum(), "results/pinn2/tables/m1_runs.csv")
    add("B2 finals", "Round-3 finals M1: 5 methods incl. hybrid (30,000 steps x seeds)", len(r3), 30000, r3.wall_s.sum(), "results/pinn2/tables/m1_runs.csv", "includes extra seeds if present")
    m2 = pd.read_csv(TAB / "m2_runs.csv")
    add("B2 finals", "M2 few-label runs, all methods and sizes (5,000 steps each)", len(m2), 5000, m2.wall_s.sum(), "results/pinn2/tables/m2_runs.csv")
    lg = pd.read_csv(TAB / "m1_long_runs.csv") if (TAB / "m1_long_runs.csv").exists() else pd.DataFrame(columns=["wall_s", "steps"])
    if len(lg):
        add("B2 long runs", "Long runs (100,000 / 200,000 steps)", len(lg), float(lg.steps.mean()), lg.wall_s.sum(), "results/pinn2/tables/m1_long_runs.csv")
    for fname, label in (("m1_ema_runs.csv", "Weight-averaging (EMA) confirmation runs (30,000 steps)"), ("m1_big_runs.csv", "Four-times-more-labels runs (30,000 steps)"), ("polish.csv", "Polishing runs: late large batch and second-order fine-tune")):
        f = TAB / fname
        if f.exists():
            d = pd.read_csv(f)
            wall = d.wall_s.sum() if "wall_s" in d else 0.0
            add("B2 finals", label, len(d), float(d.steps.mean()) if "steps" in d else 30000.0, wall, f"results/pinn2/tables/{fname}")
    for name, label in (("pinn_calib", "D: accelerated calibration, shipped surrogate (118 test days; exact and accelerated fits both timed)"),
                        ("pinn_calib_hybrid", "D: accelerated calibration, hybrid surrogate (118 test days)")):
        f = RES / name / "per_day.csv"
        if f.exists():
            d = pd.read_csv(f)
            add("Calibration", label, len(d), 0, (d.sec_exact.sum() + d.sec_accel.sum()), f"results/{name}/per_day.csv", "calibration runs, not optimiser steps")
    bs = json.load(open(RES / "baseline_starts" / "headline.json"))
    sec32 = [x for x in bs["by_starts"] if x["starts"] == 32][0]["mean_wall_sec"]
    add("Calibration", "F2: exact 32-start baseline (118 days)", bs["n_days"], 0, sec32 * bs["n_days"], "results/baseline_starts/headline.json", "run in 3 parallel shards under load")
    fs = 0
    tot = 0
    for f in (HERE / "logs" / "progress").glob("fs_*_00.json"):
        j = json.load(open(f))
        fs += j.get("done", 0)
        tot += j.get("total", 0)
    rows.append({"group": "Full-sample (F1)", "what": "All 1,173 test days: calibration, attribution, buckets, crosssection, identifiability (steps done so far)", "runs": fs, "optimiser_steps": 0,
                 "run_time_h": float("nan"), "source": "logs/progress/fs_*_00.json", "note": f"{fs:,} of {tot:,} counted steps; still running"})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ tests
def tests_ledger():
    rows = []
    for f in sorted((HERE / "tests").glob("test_*.py")):
        src = f.read_text()
        tree = ast.parse(src)
        n = sum(1 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"))
        doc = (ast.get_docstring(tree) or "").strip().split("\n")[0]
        rows.append({"file": f"tests/{f.name}", "test_functions": n, "purpose": doc})
    return pd.DataFrame(rows)


def pytest_summary():
    f = HERE / "logs" / "pytest_full.log"
    txt = re.sub(r"\x1b\[[0-9;]*m", "", f.read_text())
    m = re.findall(r"(\d+ passed[^\n]*)", txt)
    return {"line": m[-1].strip() if m else "not available", "when": datetime.fromtimestamp(f.stat().st_mtime).strftime("%a %d %b %H:%M")}


# ------------------------------------------------------------------ checks (headline numbers read from the files)
def checks_ledger():
    rows = []

    def add(area, what, result, src):
        rows.append({"area": area, "what_it_tests": what, "result": result, "source": src})

    s3 = pd.read_csv(TAB / "m1_summary_r3.csv").set_index("method")
    g = lambda m, k: s3.loc[m, k + "_mean"]
    add("B2 surrogate comparison", "Full labels, 30,000 steps, 3 seeds, real held-out chains (mean IV error, vol points)",
        "differential ANN {:.4f}; hybrid {:.4f}; ANN {:.4f}; new PINN {:.4f}; old PINN {:.4f}".format(g("dann_r3", "real_mean"), g("hybrid_r3", "real_mean"), g("ann_r3", "real_mean"), g("pinn_new_r3", "real_mean"), g("pinn_old_r3", "real_mean")),
        "results/pinn2/README.md")
    add("B2 surrogate comparison", "Physics-consistency: median gamma error and PDE residual RMS",
        "hybrid gamma {:.4f} / residual {:.2f}; differential ANN {:.4f} / {:.2f}; ANN {:.4f} / {:.2f}".format(g("hybrid_r3", "gamma_med"), g("hybrid_r3", "res_rms"), g("dann_r3", "gamma_med"), g("dann_r3", "res_rms"), g("ann_r3", "gamma_med"), g("ann_r3", "res_rms")),
        "results/pinn2/tables/m1_summary_r3.csv")
    s2 = pd.read_csv(TAB / "m2_summary_r3.csv")
    pv = s2.pivot(index="size", columns="method", values="real_mean_mean")
    add("B2 few labels", "5,000 steps at 100 / 300 / 1,000 / 10,000 labelled rows (mean IV error)",
        "hybrid " + " / ".join(f"{pv.loc[i, 'hybrid_r3']:.3f}" for i in pv.index) + "; differential ANN " + " / ".join(f"{pv.loc[i, 'dann_r3']:.3f}" for i in pv.index), "results/pinn2/tables/m2_summary_r3.csv")
    if (TAB / "m1_long_runs.csv").exists():
        lg = pd.read_csv(TAB / "m1_long_runs.csv")
        for m, d in lg.groupby("method"):
            add("B2 long runs", f"{m} (exploratory)", f"mean IV error {d.real_mean.mean():.4f} +- {d.real_mean.std(ddof=1) if len(d) > 1 else 0:.4f} over {len(d)} seeds", "results/pinn2/tables/m1_long_runs.csv")
    if (TAB / "ensemble.csv").exists():
        en = pd.read_csv(TAB / "ensemble.csv")
        for _, r in en.iterrows():
            add("B2 ensembles (exploratory)", f"{r.method} {r.steps}: average of 3 seeds vs single network", f"single {r.real_mean_single_mean:.4f} -> ensemble {r.real_mean_ensemble:.4f}", "results/pinn2/tables/ensemble.csv")
    for name, label in (("pinn_calib", "shipped surrogate"), ("pinn_calib_hybrid", "hybrid surrogate")):
        f = RES / name / "headline.json"
        if f.exists():
            h = json.load(open(f))
            pair = pd.read_csv(RES / name / "accuracy_paired.csv").iloc[0]
            add("D accelerated calibration", f"118 paired test days, {label}: IV RMSE accelerated minus exact (95% CI), speed-up",
                "{:+.4f} ({:+.4f}, {:+.4f}); wall speed-up {:.1f}x, exact-call ratio {:.1f}x".format(pair.mean_diff, pair.ci95_lo, pair.ci95_hi, h["speedup_wall_total"]["est"], h["call_ratio"]["est"]), f"results/{name}/headline.json")
    bs = json.load(open(RES / "baseline_starts" / "headline.json"))
    a32 = [x for x in bs["accelerated_vs_baselines"] if x["baseline"].startswith("32")][0]
    add("F2 stronger baseline", "Exact calibration with 32 starts instead of 4 (118 days)", "accelerated costs {:+.2f}% objective vs 32-start exact; {} of {} days within 1% or better; exact-call ratio {:.0f}x".format(a32["mean_pct_cost_gap"], a32["days_accel_cost_within_1pct_or_better"], bs["n_days"], a32["speedup_exact_calls_ratio_of_means"]), "results/baseline_starts/headline.json")
    sm = pd.read_csv(RES / "benchmark_strong" / "summary.csv")
    r = sm[(sm.quotes == "all") & (sm.benchmark.str.startswith("(a)"))].iloc[0]
    add("F2 stronger benchmarks", "Jump model + misfit vs tuned linear-wing benchmark, 1,173 test days, all quotes", f"model minus benchmark {r.model_minus_benchmark:+.4f} ({r.ci95_lo:+.4f}, {r.ci95_hi:+.4f}): {r.verdict}", "results/benchmark_strong/summary.csv")
    rc = json.load(open(RES / "trading_reality_check" / "headline.json"))["reality_check"][-1]
    add("Trading", "White Reality Check over 8 strategy variants, 2% cost per side", f"best variant ({rc['best_variant']}) p = {rc['p_value']:.4f}; with a one-day entry delay no variant has a significant edge", "results/trading_reality_check/README.md")
    sb = pd.read_csv(RES / "sureness" / "buckets_test.csv")
    d = sb[(sb.entry == "same close") & (sb.signal == "rich_cheap_edge")].sort_values("bucket")
    add("Trading", "Sureness score v1: hit rate by score quartile (rich/cheap, same close)", " / ".join(f"{x:.1f}" for x in d.hit_rate_per_100) + " wins per 100 (lowest to highest score); returns not ordered", "results/sureness/README.md")
    mc = RES / "mc_precision" / "summary.json"
    if mc.exists():
        add("Pricer", "Monte Carlo precision check, 5 million path pairs per case", "see summary", "results/mc_precision/summary.json")
    ver = (RES / "VERIFICATION.md").read_text().split("\n")
    add("Independent verification", "Clean-clone environment test and independent re-derivation (Phase 8)", next((l.strip("* ") for l in ver if l.startswith("**Verdict")), "see file")[:260], "results/VERIFICATION.md")
    pv_ = (RES / "pricer_validation" / "README.md").read_text().split("\n")
    add("Pricer", "Exact pricer cross-checks: COS, Lewis, Monte Carlo, mpmath", " ".join(l for l in pv_ if l.strip() and not l.startswith("#"))[:300], "results/pricer_validation/README.md")
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ logs
def log_text():
    txt = (HERE / "logs" / "overnight.log").read_text()
    (OUT / "overnight_log.txt").write_text(txt)
    return txt


def log_files():
    rows = []
    for f in sorted((HERE / "logs").glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)[:60]:
        if f.is_file():
            rows.append((f.name, f.stat().st_size, datetime.fromtimestamp(f.stat().st_mtime).strftime("%d %b %H:%M")))
    return rows


# ------------------------------------------------------------------ build
hrs = safe(hours, {"start": "n/a", "now": "n/a", "elapsed_h": float("nan"), "elapsed_days": float("nan"), "window_days": float("nan")})
cl = safe(compute_ledger, pd.DataFrame())
tl = safe(tests_ledger, pd.DataFrame())
ps = safe(pytest_summary, {"line": "not available", "when": ""})
ck = safe(checks_ledger, pd.DataFrame())
lg = safe(log_text, "")
lf = safe(log_files, [])
cl.to_csv(OUT / "compute_ledger.csv", index=False)
tl.to_csv(OUT / "tests_ledger.csv", index=False)
ck.to_csv(OUT / "checks_ledger.csv", index=False)

tot_h = cl.run_time_h.sum(skipna=True) if len(cl) else float("nan")
tot_steps = int(cl.optimiser_steps.sum()) if len(cl) else 0
tot_runs = int(cl[cl.group.str.startswith("B2")].runs.sum()) if len(cl) else 0
n_tests = int(tl.test_functions.sum()) if len(tl) else 0
json.dump({"generated": datetime.now().isoformat(timespec="seconds"), "hours": hrs, "summed_run_time_h": tot_h, "optimiser_steps": tot_steps, "b2_training_runs": tot_runs,
           "test_functions": n_tests, "pytest": ps, "errors": errors}, open(OUT / "record.json", "w"), indent=1, default=str)


def table(df, cols, heads, numfmt=None):
    out = ["<table><thead><tr>" + "".join(f"<th>{H(h)}</th>" for h in heads) + "</tr></thead><tbody>"]
    for _, r in df.iterrows():
        tds = []
        for c in cols:
            v = r[c]
            if numfmt and c in numfmt and isinstance(v, (int, float)) and v == v:
                v = numfmt[c].format(v)
            elif isinstance(v, float) and v != v:
                v = "n/a"
            tds.append(f"<td>{H(str(v))}</td>")
        out.append("<tr>" + "".join(tds) + "</tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Double Heston 2.0 Record</title>
<style>
:root{{--bg:#f7f7f4;--fg:#1a1d21;--mut:#5d6570;--card:#fff;--line:#dcdfe3;--acc:#1f6f64}}
@media (prefers-color-scheme:dark){{:root{{--bg:#12151a;--fg:#e8eaed;--mut:#9aa3ad;--card:#1b2027;--line:#2c333c;--acc:#5fc4b3}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:32px 16px 80px}}h1{{font-size:2rem;margin:0 0 4px}}h2{{margin:44px 0 10px;font-size:1.35rem;border-bottom:1px solid var(--line);padding-bottom:6px}}
.sub{{color:var(--mut);margin:0 0 24px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}}.card b{{display:block;font-size:1.7rem;color:var(--acc)}}.card span{{color:var(--mut);font-size:.9rem}}
table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:.9rem}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}}th{{background:rgba(127,127,127,.1)}}
.wrap{{overflow-x:auto}}pre{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;overflow:auto;max-height:420px;font-size:.8rem;white-space:pre-wrap}}
.note{{color:var(--mut);font-size:.9rem}}code{{font-size:.85em}}
</style></head><body><main>
<h1>Double Heston 2.0: record of hours, tests and computing</h1>
<p class="sub">Generated {datetime.now().strftime('%a %d %b %Y %H:%M')} from the files in the repository (<code>scripts/make_record.py</code>). Nothing here is deployed; numbers are read from the tables named in each row.</p>

<h2>Hours given</h2>
<div class="grid">
<div class="card"><b>{hrs['elapsed_h']:.1f} h</b><span>elapsed since the 2.0 plan was written ({H(hrs['start'])})</span></div>
<div class="card"><b>{hrs['window_days']:.1f} of 9 days</b><span>into the window you gave: 5 days assumed from Fri 9 Oct, extended on 10 Oct to Sat 17 Oct</span></div>
<div class="card"><b>{tot_h:,.0f} h</b><span>summed machine run time recorded in the tables (jobs overlapped, so this exceeds elapsed time)</span></div>
<div class="card"><b>Mon 19 Oct</b><span>exhibition; computing runs until Sat 17 Oct, then verification and rehearsal only</span></div>
</div>

<h2>Computing done</h2>
<div class="grid">
<div class="card"><b>{tot_runs:,}</b><span>neural-network training runs recorded (B2: tuning, finals, long runs)</span></div>
<div class="card"><b>{tot_steps/1e6:,.1f} M</b><span>optimiser steps in those runs</span></div>
<div class="card"><b>{n_tests}</b><span>automated test functions in the repository</span></div>
</div>
<p class="note">Earlier work (walk-forward calibrations over ten years, ablations, trading tests) was computed before B2; the project's own figure for rebuilding the walk-forwards from scratch is about 22 hours (see <code>results/VERIFICATION.md</code>), and it is not repeated in the table below.</p>
<div class="wrap">{table(cl, ['group','what','runs','optimiser_steps','run_time_h','source','note'], ['Group','What','Runs','Optimiser steps','Run time (h)','Source','Note'], {'run_time_h':'{:,.1f}','optimiser_steps':'{:,}','runs':'{:,}'}) if len(cl) else '<p>not available</p>'}</div>

<h2>Tests</h2>
<p><b>Latest full run:</b> {H(ps['line'])} (log written {H(ps['when'])}). "Deselected" are the slow tests the suite skips by default; "xfailed" are expected failures documented in the tests.</p>
<div class="wrap">{table(tl, ['file','test_functions','purpose'], ['File','Test functions','What it covers (first docstring line)']) if len(tl) else '<p>not available</p>'}</div>

<h2>Checks and experiments, with results</h2>
<p class="note">Selection of settings used the development period only; held-out results are quoted once. "Exploratory" means it was not in the original protocol and is not counted as a win.</p>
<div class="wrap">{table(ck, ['area','what_it_tests','result','source'], ['Area','What it tests','Result','Source']) if len(ck) else '<p>not available</p>'}</div>

<h2>Logs</h2>
<p class="note">Incident and milestone log of the overnight runs (<code>logs/overnight.log</code>, copied to <code>results/record/overnight_log.txt</code>).</p>
<pre>{H(lg)}</pre>
<p class="note">Most recently written log files in <code>logs/</code>:</p>
<div class="wrap"><table><thead><tr><th>File</th><th>Size (bytes)</th><th>Last written</th></tr></thead><tbody>{''.join(f'<tr><td>{H(n)}</td><td>{s:,}</td><td>{H(t)}</td></tr>' for n, s, t in lf)}</tbody></table></div>

<h2>Limits of this record</h2>
<ul class="note">
<li>Run times are summed from per-run wall-clock values; several jobs shared the CPU, so individual times are not comparable with each other.</li>
<li>The page counts what is in the tables; work that left no table (for example discarded probes) is not counted.</li>
<li>Test counts are test functions; parametrised tests run more cases than functions.</li>
{''.join(f'<li>Build warning: {H(e)}</li>' for e in errors)}
</ul>
</main></body></html>"""
(OUT / "index.html").write_text(page)
print("wrote", OUT / "index.html", "| elapsed %.1f h | summed run time %.0f h | runs %d | steps %.1f M | tests %d | warnings %d" % (hrs["elapsed_h"], tot_h, tot_runs, tot_steps / 1e6, n_tests, len(errors)))
for e in errors:
    print(" warning:", e)
