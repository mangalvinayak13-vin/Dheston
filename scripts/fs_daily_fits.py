"""Full-sample run of scripts/exp_daily_fits.py (all test days, fixed stratified random order, resumable). Run: python3 scripts/fs_daily_fits.py
Method choices are the original's; only the day set, cache (results/_cache_full/) and output folder (results/full_sample/daily_fits/raw) change."""
import fs_common as F

if __name__ == "__main__":
    F.run_exp("fits", "exp_daily_fits", "daily_fits")
