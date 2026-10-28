"""Full-sample run of scripts/exp_pinn_calib.py (the frozen PINN-accelerated calibration, test stage, on all test days).

    python3 scripts/fs_pinn_calib.py test      # resumable, one process (the original timing protocol), days in the fixed stratified random order
    python3 scripts/fs_pinn_calib.py report    # tables/figures from whatever days are cached (partial is fine)

The frozen config is copied unchanged from results/pinn_calib/frozen_config.json; the design stage is NOT rerun. The exact-pricer comparison
fit per day (c2 cache) comes from the full-sample daily fits (results/_cache_full/daily_fits). Output: results/full_sample/pinn_calib/raw.
Timing caveat: the original timed exact vs accelerated fits one day after the other on a loaded laptop; the same holds here (load recorded per day).
"""
import fs_common as F
import c2_common as C

import pickle
import shutil
import sys

import pandas as pd


def setup():
    F.install("pinncal")
    import exp_pinn_calib as E
    S = C.load_all()
    order = F.build_order(S)
    F.STATE["total"] = len(order)
    if F.SMOKE:
        order = order[:F.SMOKE_DAYS]
    F.STATE["n"] = len(order)
    out = F.mkout("pinn_calib")
    E.OUT = out
    E.CACHE = F.CACHE_FULL / "pinn_calib"
    E.N_DESIGN_DAYS = 0
    E.N_TEST_DAYS = len(order)
    E.progress = lambda done, total: F.write_progress("pinncal", done, total)
    dev = [i for i, s in enumerate(S) if s.day < E.SPLIT]
    E.load_world = lambda: (S, dev[::25], list(order))
    sample_csv = F.FS / "pinn_calib" / "sample_days_order.csv"
    pd.DataFrame({"day": [S[i].day.isoformat() for i in order]}).to_csv(sample_csv, index=False)
    E.SAMPLE_CSV = sample_csv
    if not (out / "frozen_config.json").exists():
        shutil.copy(C.RES / "pinn_calib" / "frozen_config.json", out / "frozen_config.json")
    return E, S, order


def assemble_c2(S, order):
    """The exact-calibration comparison records the test stage reads: {("dh", i): fit} from the full-sample daily fits."""
    d = {}
    for i in order:
        if F.has("daily_fits", ("dh", i)):
            r = F.load_one("daily_fits", ("dh", i))
            if "error" not in r:
                d[("dh", i)] = r
    p = F.CACHE_FULL / "daily_fits_assembled_dh.pkl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "wb") as f:
        pickle.dump(d, f)
    missing = [i for i in order if ("dh", i) not in d]
    if missing:
        raise SystemExit(f"{len(missing)} days have no full-sample daily dh fit yet; run scripts/fs_daily_fits.py first")
    return p


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    E, S, order = setup()
    if cmd == "test":
        E.C2_CACHE = assemble_c2(S, order)
        E.test()
        # the original's final progress call is per day; make sure the file ends at done == total
        F.write_progress("pinncal", len(order), len(order))
    elif cmd == "report":
        res = E.load_cache("test_days.pkl")
        E.N_TEST_DAYS = len(res)
        F.STATE["n"] = len(res)
        E.report()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
