"""One command to refresh both fresh sites after any result changes:   python3 scripts/refresh_site.py
   1. scripts/make_record.py (hours, runs, steps, tests -> results/record/record.json)  2. scripts/make_viva.py (headline numbers)  3. scripts/build_dh2_site.py (page data for both sites, charts, 3D page)
   4. site_src/public_words_check.py (fails if any public text says version / upgrade / before-and-after).   Nothing is deployed."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for step in (["scripts/make_record.py"], ["scripts/make_viva.py"], ["scripts/build_dh2_site.py"], ["site_src/public_words_check.py"]):
    print("==>", " ".join(step), flush=True)
    r = subprocess.run([sys.executable, *step], cwd=ROOT)
    if r.returncode:
        sys.exit(f"step failed: {' '.join(step)}")
print("refreshed; now run: node site_src/site_check.mjs <preview-url> <out-dir>  (render, overflow and wording check)")
