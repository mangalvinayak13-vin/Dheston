"""Full-sample run of exp_crosssection.py (all test days, fixed stratified random order, resumable). Run: python3 fs_crosssection.py
Method choices are the original's; only the day set, cache (results/_cache_full/) and output folder (results/full_sample/crosssection/raw) change."""
import fs_common as F

if __name__ == "__main__":
    F.run_exp("crosssection", "exp_crosssection", "crosssection")
