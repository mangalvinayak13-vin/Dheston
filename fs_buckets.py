"""Full-sample run of exp_buckets.py (all test days, fixed stratified random order, resumable). Run: python3 fs_buckets.py
Method choices are the original's; only the day set, cache (results/_cache_full/) and output folder (results/full_sample/buckets/raw) change."""
import fs_common as F

if __name__ == "__main__":
    F.run_exp("buckets", "exp_buckets", "buckets")
