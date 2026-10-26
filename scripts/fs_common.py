"""Full-sample (all test days) variants of the 118-day C2 experiments.  Nothing in an existing script or result is edited.

The original scripts (exp_*.py, c2_*.py) are imported and run unchanged; this module patches, at run time and only inside the new process,
exactly four things in c2_common: the day sample (all test-period days instead of every 10th), the cache (one file per task under
results/_cache_full/<name>/), the progress file name (logs/progress/fs_<task>_00.json) and the task runner (3 workers, each worker writes
its own result file, so a kill loses only the tasks in flight).  Every method choice (objectives, starts, seeds, budgets) is the original's.

ORDER.  results/full_sample/order.csv fixes ONE seeded order of all test days, stratified by year (each year shuffled, then the years are
merged by relative position), so any prefix of the order is a random sample with the right year mix.  Tasks are dispatched in that order,
so at any moment the finished days are (nearly) a prefix.  Partial reports (FS_PARTIAL=1) use the longest fully finished prefix.

Environment: FS_SMOKE=1  3 days, scratch cache (results/_cache_full_smoke) and scratch output (results/full_sample_smoke), no progress files.
             FS_PARTIAL=1  never compute (except the 10-date replication check): use only the finished prefix.
"""
from __future__ import annotations

import json
import os
import pickle
import re
import sys
from pathlib import Path

import numpy as np

import c2_common as C

SMOKE = os.environ.get("FS_SMOKE") == "1"
PARTIAL = os.environ.get("FS_PARTIAL") == "1"
SMOKE_DAYS = 3
ROOT = C.ROOT
FS = C.RES / ("full_sample_smoke" if SMOKE else "full_sample")
CACHE_FULL = C.RES / ("_cache_full_smoke" if SMOKE else "_cache_full")
ORDER_CSV = C.RES / "full_sample" / "order.csv"
ORDER_SEED = 20261009
N_WORKERS = 3

STATE = {"n": 0, "total": 0, "task": None}


# ------------------------------------------------------------------ the fixed, year-stratified order
def build_order(S) -> list[int]:
    """Indices (into S) of all test-period days, in the fixed stratified random order. Written once to results/full_sample/order.csv."""
    test = [i for i, s in enumerate(S) if s.day >= C.SPLIT]
    if ORDER_CSV.exists():
        import pandas as pd
        o = pd.read_csv(ORDER_CSV)
        idx = [int(v) for v in o["index"]]
        assert sorted(idx) == sorted(test) and all(S[i].day.isoformat() == d for i, d in zip(idx, o["day"])), "order.csv does not match the data"
        return idx
    rng = np.random.default_rng(ORDER_SEED)
    by_year: dict[int, list[int]] = {}
    for i in test:
        by_year.setdefault(S[i].day.year, []).append(i)
    keyed = []
    for y in sorted(by_year):
        ids = list(by_year[y])
        rng.shuffle(ids)
        n = len(ids)
        for r, i in enumerate(ids):
            keyed.append(((r + rng.uniform()) / n, i))
    keyed.sort()
    idx = [i for _, i in keyed]
    ORDER_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(ORDER_CSV, "w") as f:
        f.write("rank,index,day\n")
        for r, i in enumerate(idx):
            f.write(f"{r},{i},{S[i].day.isoformat()}\n")
    return idx


# ------------------------------------------------------------------ per-key cache
def _fname(key) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", repr(key)).strip("_") + ".pkl"


def cache_dir(name: str) -> Path:
    return CACHE_FULL / name


def has(name: str, key) -> bool:
    return (cache_dir(name) / _fname(key)).exists()


def load_one(name: str, key):
    with open(cache_dir(name) / _fname(key), "rb") as f:
        return pickle.load(f)[1]


def _run_save(fn, key, args, path):
    """Runs in a worker: compute, write the result file atomically, return only the key."""
    try:
        r = fn(*args)
    except Exception as e:
        r = {"error": repr(e)}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp%d" % os.getpid())
    with open(tmp, "wb") as f:
        pickle.dump((key, r), f)
    tmp.replace(path)
    return key


def _ok(name: str, key) -> bool:
    p = cache_dir(name) / _fname(key)
    if not p.exists():
        return False
    try:
        r = load_one(name, key)
    except Exception:
        return False
    return not (isinstance(r, dict) and "error" in r)        # a recorded error is retried on the next run


def write_progress(task: str, done: int, total: int) -> None:
    if SMOKE:
        return
    C.PROG.mkdir(parents=True, exist_ok=True)
    p = C.PROG / f"fs_{task}_00.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"done": int(done), "total": int(total)}))
    tmp.replace(p)


def pmap(fn, jobs, task: str, cache_name: str | None = None, n_jobs: int = N_WORKERS, save_every: int = 1) -> dict:
    """Drop-in for c2_common.pmap: same signature and return value, one cache file per job, jobs dispatched in the given order."""
    from joblib import Parallel, delayed
    cname = cache_name or f"_nocache_{task}"
    todo = [(k, a) for k, a in jobs if not _ok(cname, k)]
    total, base = len(jobs), len(jobs) - len(todo)
    write_progress(task, base, total)
    if todo and PARTIAL and cname != "repl":
        raise RuntimeError(f"partial mode never computes: {len(todo)} of {total} '{cname}' jobs are missing")
    if todo:
        if PARTIAL:
            n_jobs = 1
        gen = Parallel(n_jobs=n_jobs, return_as="generator_unordered", batch_size=1)(
            delayed(_run_save)(fn, k, a, cache_dir(cname) / _fname(k)) for k, a in todo)
        n = 0
        for _ in gen:
            n += 1
            write_progress(task, base + n, total)
    return {k: load_one(cname, k) for k, _ in jobs}


# ------------------------------------------------------------------ day completeness per task (for partial reports)
def _keys_fits(i):
    return [("daily_fits", (m, i)) for m in C.MODELS]


NEEDS = {
    "fits": _keys_fits,
    "buckets": _keys_fits,
    "attribution": lambda i: _keys_fits(i) + [("attr_steps", (s, i)) for s in (0, 1, 2)],
    "crosssection": lambda i: [("xsec", ("random", i, sd)) for sd in (0, 1, 2)] + [("xsec", ("maturity", i, 0))],
    "identifiability": lambda i: [("ident", (m, i)) for m in ("dh", "dhj")],
}


def complete_prefix(order, task: str) -> list[int]:
    need = NEEDS[task]
    out = []
    for i in order:
        if all(_ok(n, k) for n, k in need(i)):
            out.append(i)
        else:
            break
    return out


def n_done_days(order, task: str) -> int:
    """Days with all the task's results present (not necessarily a prefix)."""
    need = NEEDS[task]
    return sum(all(_ok(n, k) for n, k in need(i)) for i in order)


# ------------------------------------------------------------------ install into c2_common
def install(task: str) -> None:
    """Patch c2_common for this process: sample, runner, progress, and the stale '118' wording in figure titles."""
    STATE["task"] = task

    def load_sample():
        S = C.load_all()
        order = build_order(S)
        STATE["total"] = len(order)
        if SMOKE:
            order = order[:SMOKE_DAYS]
        if PARTIAL:
            order = complete_prefix(order, task)
        STATE["n"] = len(order)
        return S, order

    C.load_sample = load_sample
    C.pmap = pmap
    C.write_progress = write_progress
    import matplotlib.figure as mf
    _orig = mf.Figure.suptitle

    def suptitle(self, t, *a, **k):
        return _orig(self, t.replace("118 sampled test days", f"{STATE['n']} of {STATE['total']:,} test days, random sample"), *a, **k)

    mf.Figure.suptitle = suptitle


def fix_text(s: str, n: int, total: int) -> str:
    """Reword the sample description in a README the original script wrote (the script text describes the 118-day sample)."""
    rep = [("every 10th trading day of the test period (2022-01-01 onward)", "a random year-stratified subset of the test-period trading days (2022-01-01 onward)"),
           ("every 10th test-period trading day", "a random year-stratified subset of the test-period trading days"),
           ("The sample is 118 days spaced 10 trading days apart, so", f"The sample is {n} randomly drawn days, so"),
           ("over 118 days", f"over {n} days")]
    for a, b in rep:
        s = s.replace(a, b)
    banner = (f"> **Full-sample run, generated by `scripts/fs_report.py` from the script `exp_*.py` unchanged.** {n} of {total:,} test-period days are included "
              f"(a fixed, seeded, year-stratified random order, so any partial result is a random sample). The script text below was written for the 118-day "
              f"sample; wording about 'every 10th day' / '118' has been replaced where it appeared, anything else of that kind refers to the original run. "
              f"The numbers are produced by the script from the cached fits.\n\n")
    return banner + s


def mkout(name: str) -> Path:
    """Raw output folder for a task: results/full_sample[_smoke]/<name>/raw."""
    p = FS / name / "raw"
    p.mkdir(parents=True, exist_ok=True)
    return p


def run_exp(task: str, module: str, out_name: str, patch=None) -> None:
    """Import the original experiment module unchanged, redirect its OUT, run its main()."""
    install(task)
    import importlib
    E = importlib.import_module(module)
    E.OUT = mkout(out_name)
    if patch:
        patch(E)
    E.main()
    rd = E.OUT / "README.md"
    if rd.exists():
        rd.write_text(fix_text(rd.read_text(), STATE["n"], STATE["total"]))
