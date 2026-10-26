"""Public-wording gate for the built sites: fails (exit 1) if any VISIBLE text, title, description or shipped data string contains version / upgrade / before-and-after wording.
    python3 site_src/public_words_check.py      (run by scripts/refresh_site.py after every build)
Scans, in both fresh site folders: *.html (visible text, title, meta, alt), the string values of assets/data/content.json and assets/data/pricer.json, surface.html,
and the file names shipped under website/ (no 'dh2', 'v2', ... in a public path).  Numeric values such as 'sigma2 about 1 to 2.5' are written so they do not match.
"""
import json
import os
import re
import sys
from pathlib import Path

SHOTS = Path(os.environ.get("DH2_SITES_ROOT", "/Users/vinayakmangal/Everything related to my projects/double-heston-inverse-calibration/.claude/worktrees/complete-training/wild/.shots"))
SITES = [SHOTS / "fresh_nb" / "website", SHOTS / "fresh_simple" / "website"]
BAD = re.compile(r"2\.0|\bv2\b|\bv1\b|DH\s?2|DH\s?1|\b1\.0\b|\bversions?\b|upgrad|original|earlier version|first-round|first round|dh2", re.I)


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from strings(k) if False else ()
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


def visible_html(t):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    attrs = " ".join(re.findall(r'(?:title|alt|content|aria-label)="([^"]*)"', t))
    return re.sub(r"<[^>]+>", " ", t) + " " + attrs


bad = 0
for site in SITES:
    hits = []
    for f in list(site.glob("*.html")):
        for m in BAD.finditer(visible_html(f.read_text())):
            hits.append((f.name, m.group(0)))
    for name in ("content.json", "pricer.json"):
        p = site / "assets" / "data" / name
        if p.exists():
            for sv in strings(json.loads(p.read_text())):
                for m in BAD.finditer(sv):
                    hits.append((name, sv[max(0, m.start() - 40): m.end() + 30].replace("\n", " ")))
    for p in site.rglob("*"):
        rel = str(p.relative_to(site))
        if p.is_file() and not rel.startswith(("tools", "snapshots", "assets/fonts", "assets/video")) and re.search(r"dh2|v2|2\.0|\bversion|upgrade", rel, re.I):
            hits.append(("path", rel))
    print(f"{site.parent.name}: {len(hits)} public hit(s)")
    for h in hits[:30]:
        print("   ", h)
    bad += len(hits)
sys.exit(1 if bad else 0)
