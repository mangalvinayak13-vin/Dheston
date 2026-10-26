# Exhibition site, rebuilt from scratch (14 Oct 2026): pages, layout and reasons

Why rebuild: the earlier fresh sites were a heavy JavaScript-module app (page content fetched as JSON and drawn in the browser); one viewer saw a blank page. The new site is plain static HTML generated at build time, so it works from a double-click (file://), on any static host, in Chrome, Safari, Firefox and phones, and still shows all its content with JavaScript off.

**Themes (user decision, 14 Oct): the live sites' six themes are kept exactly** (springboard, glass, ferro, amber, instrument, trading; same palettes, fonts, cards, hero, ticker, nav, light/dark, switcher, ferro default). The live sites' own stylesheets (`assets/css/fonts.css`, `base.css`, `themes/*.css`) and fonts are copied in unchanged; the markup is a Python port of the live sites' theme renderers, so every theme gets its own class structure. Each page is baked six times (one copy per theme) and CSS shows the copy matching `<html data-theme>`; the boot script honours `?theme=` / `?mode=` and localStorage (in try/catch), the default (ferro, light) is in the HTML itself, and the plain-JS switcher only flips attributes. Cost: pages are 350 to 780 KB uncompressed (mostly repeated icons); they compress about tenfold.

## Pages (nav order follows the 8-minute talk)
| Page | File | Why it exists |
|---|---|---|
| Home | index.html | The claim in one line, the five headline numbers, two proof tiles (hardest days, live check), where to look, a short Limits list. Strongest true results first. |
| Live prices | live.html | The one thing 30 students can watch: the NIFTY chain with market price beside model price and the gap. A baked, labelled saved snapshot (12 Oct 2026 13:23 IST) priced with the site's own pricer; plain JS upgrades it to live Upstox quotes on the deployed site and says SAVED SNAPSHOT / LIVE / LAST PRICES. |
| The model | model.html | Accuracy (learning curve, table, 2.7x), the final model and the narrow win, physics (gamma), few labels, averaging, calibration 4.5x, hardest days, early live check, validity range with exact-pricer fallback, then Limits. |
| Trading | trading.html | 2022-26 backtest first (beats luck), costs (break-even about 5.8% per side), then the longer 2016-26 history with the 19 Sep 2019 day, best and worst days, position sizing, cash reserve, then Limits (ideas that failed). Links the optional 3D strategy page. |
| Evidence | evidence.html | Every test in one table with a verdict, strongest first, failures included; how the tests were run; the work behind it (hours, runs, steps, code tests). Replaces the earlier About and Results pages. |
| How it works | how-it-works.html | The physics in plain words (diffusion, two hidden temperatures, physics-informed network), the method, the data, a glossary. Replaces the equations page. |
| Team | team.html | Names, roll numbers, professor. |
| References | references.html | Papers and data sources. |
| 3D strategy surface (not in the nav) | surface3d.html | Standalone plotly page (vendored locally), linked from Trading. |

Dropped: Market (the NSE price browser) and the separate About, Finding and Networks pages; they duplicated material now on Model/Evidence/How it works, and the Market page needed the heavy chart app. Kept: references, the Live chain, the team page.

## Rules built in
* Public name is "Double Heston": no version labels, no comparison to a previous version (`site_builder/gate.py` greps visible text, titles, meta, alt text, aria labels and file names).
* Every number is generated from result files by `python3 site_builder/build_site.py` (reads `Dheston/results/**`, `data/results/`; no hand-typed result); `gate.py` re-reads the result files independently and asserts 38 headline numbers appear on the right pages.
* Caveats stay: a Limits section lower on every page and a footnote beside numbers that need it (NIFTY 50 only; notional stake; valid range with exact-pricer fallback; 2022-26 vs full history with the 19 Sep 2019 day). Nothing is deleted or softened; wins are called narrow; "every test pre-registered" is not claimed (the stake and reserve tables were explored afterwards, and the site says so).
* No external request at load: fonts, icons, plotly and charts (inline SVG) are all local.
