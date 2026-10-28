# Site structure for the exhibition (decided 13 Oct 2026; 2 examiners + about 30 students; an 8-minute live walk-through)

Rule: the order of the navigation is the order of the talk. Same UI as the live sites (themes, blocks, charts); only the page list and the 2.0 content change.
Live sites and their branches (`night-build`, `simple-text`) are untouched; the new site lives on `fresh-night` (technical wording) and `fresh-simple` (plain wording).

| # | Page (file) | Decision | What it is for in the talk | Why |
|---|---|---|---|---|
| 1 | Home (`index.html`) | KEEP, shortened | 1 minute: what 2.0 is in three lines and the headline numbers | The "journey" timeline and the "what we did" list from version 1 are removed from Home (they are history, not the 2.0 answer). The hero, the 2.0 panel with the headline numbers, the 3D PINN-vs-ANN demonstration and the key-numbers block stay. |
| 2 | Live prices (`model.html`, label "Live prices") | KEEP, relabelled | 2 minutes: live NIFTY chain from Upstox with the market price next to the Double Heston price and the model-minus-market gap | This is the one thing that moves in front of the students. It already loads the live chain from `/api/price?chain=` and, if the feed or the internet fails, keeps the saved chain on the page and says which one it shows ("NSE close, 25 Sep" instead of "live"). That is the saved-snapshot fallback; it needs no new code. |
| 3 | Fast pricer (`networks.html`) | KEEP, rewritten with the final numbers | 2 minutes: speed, accuracy, the physics link, where it can be trusted | Final model = hybrid with EMA at 400,000 steps (narrow win over the differential ANN); learning curve extended to 400,000 steps; plain-words "why this is a physics problem" section added; validity region and exact-pricer fallback kept. |
| 4 | Trading (`trading.html`) | KEEP, extended | 2 minutes: the honest Rs 1 lakh picture | Added: the full-history equity chart (2016-2026, development vs test shading, the 19 Sep 2019 single-trade loss marked), the by-year table including the development years, the stake-size table, the cash-reserve rule and the bank-share graph, best and worst days, and the notional-stake caveat. A link to the optional 3D strategy surface. The failed ideas stay. |
| 5 | Results (`results.html`) | KEEP, becomes the Evidence page | Q&A support, not part of the 8 minutes | One honest table of every test (good, mixed and bad) plus the records (hours, runs, steps, tests). The About page's method and limits are folded in here. |
| 6 | How it works (`how-it-works.html`) | KEEP | Q&A support: the equations, the two volatility factors | Needed to explain the model if an examiner asks; unchanged. |
| 7 | Team (`team.html`) | KEEP | closing | Names and roll numbers as given: C304 Vinayak Mangal, C315 Suryansh Mishra, C372 Mihika, C376 Aishwarya Joshi; Professor Dr. Vineet Panchal. |
| 8 | References (`references.html`) | KEEP, last in the nav | Q&A support | Cheap, and an examiner may check sources. |
| - | Market (`market.html`) | DROP from the nav (stays reachable from Live prices as before) | none | Stock candlesticks for the 1.0 watchlist. 2.0 is NIFTY options only; the page distracts from the walk-through. |
| - | About (`about.html`) | MERGE into Results; the file forwards to `results.html` | none | Its method, limits and "also explored" text duplicate material now on Results; the explainer video is not set. |
| - | Finding (`finding.html`) | already a forwarder | none | unchanged |
| + | 3D strategy surface (`surface.html`) | NEW, optional, linked from Trading | optional | The interactive pot-size, banked-share, final-equity surface. It uses its own plot styling (plotly), so it is a linked extra, not part of the main flow. |

Navigation order: Home, Live prices, Fast pricer, Trading, Results, How it works, Team, References.

Numbers: every 2.0 number is read from the stored result files by `scripts/make_viva.py` and `scripts/build_dh2_site.py` (one command: `python3 scripts/make_viva.py && python3 scripts/build_dh2_site.py`); the site's JavaScript types none. After the last jobs finish (about 02:30 Wed 14 Oct) the same command updates everything.
