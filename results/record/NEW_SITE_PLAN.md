# Fresh Double Heston 2.0 sites: content plan (11 Oct 2026)

Decision (user): do not patch the live sites' text; build fresh sites with the same theme. The live sites and their branches (`night-build`, `simple-text`) are untouched.
Fresh sites = new branches cut from the live ones, so the theme, the six look variants, the live Upstox prices, the option-chain pricer and the market pages are identical:

| Site | Branch | Worktree | Wording |
|---|---|---|---|
| night (technical) | `fresh-night` (from `night-build`) | `wild/.shots/fresh_nb` | technical |
| simple | `fresh-simple` (from `simple-text`) | `wild/.shots/fresh_simple` | class-12 plain |

## What is new, page by page
| Page | Content (every number generated from result files by `scripts/build_dh2_site.py`) |
|---|---|
| Home | original story kept; new "Version 2.0" panel after the hero: error 0.0115, ensemble 0.0078, 8.0x calibration speed-up, Reality Check p; links to the three new areas |
| Fast pricer (new) | what a surrogate is; learning curve (error vs 30k/100k/200k steps, five network types, seed SD ticks); which network is best (differential ANN and EMA hybrid tie on price; hybrid best on the pricing-equation residual and gamma; plain ANN and PINN behind); ensemble 3 networks; calibration speed-up and stronger 32-start baseline; **When to trust it**: validity chart by sigma2 (log scale), rule for falling back to the exact pricer, outside-box error 4.4 vol points; sureness checker (weak, said so); benchmark tie |
| Trading (new) | short answer (same-close edge real, p = 0.0056, delayed entry none); Rs 5,000/day P&L chart with 95% intervals and the by-year table; what did not work (three pre-registered ideas, flipping, delayed entry, hedged variants); trade sureness score (wins more often, not more money) |
| Results | new "Version 2.0, every number" table (13 rows, good/mixed/bad) placed before the original findings, which stay under "The original finding" |
| About | new "Records" panel: hours, training runs, optimiser steps, tests; limits extended with the 2.0 limits |
| Team | unchanged (placeholders; names come from the user at final deployment) |
| 3D PINN-vs-ANN demo | kept, with a caveat appended (a short demonstration, not the full study) |

## How numbers stay true
`python3 scripts/make_viva.py && python3 scripts/build_dh2_site.py` rewrites `website/assets/data/dh2_site.json` in both fresh worktrees and re-runs each site's `tools/export.py` and `tools/pages.py`. The JavaScript (`core/dh2.js`) only lays the file out and draws the three charts; it types no number.
Freeze-day refresh is that one command, then commit and deploy.

## Not done on purpose
No Vercel deployment (numbers still moving: the polish job, the extra seeds). Team names pending.
