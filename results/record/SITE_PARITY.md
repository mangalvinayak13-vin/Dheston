# Small-detail parity: exhibition site against the live sites (15 Oct 2026)

How it was checked: the live sites' CSS and JS were read (nb2 and simple), the new site's behaviour was driven in headless Chrome (scripts in `site_builder/`: `motion_check.mjs`, `nav_check.mjs`, `parity_check.mjs`, `check_site.mjs`), and screenshots were viewed. "Fixed" means it was missing or worse and now passes its scripted check.

| Item | Live site | New site (before this pass) | Now | Checked by |
|---|---|---|---|---|
| Magnetic navigation (scroll rail) | ferrofluid rail (Ferro), spring-driven dashes (other themes) | missing | restored as plain script, all six themes, light and dark, keyboard, touch, reduced motion | `nav_check.mjs` (all pass) |
| Ticker strip | pauses off screen and in hidden tabs | scrolled always | pauses; NIFTY 50 only, last close 6 Oct 2026 | `nav_check.mjs`, audit |
| Theme chip and menu | click for dark mode, hold or arrow for themes | present | same; opens from the keyboard, Escape closes it | `parity_check.mjs` |
| Skip link and main focus | skip link, focus lands on main | present | confirmed: first Tab shows it, Enter moves focus to the content | `parity_check.mjs` |
| Focus rings | `:focus-visible` outlines on every control | copied CSS | same | CSS parity count (16 against 15) |
| Entrance on scroll (sections rise, scale or fade by theme) | `data-anim` plus `.is-in` through an observer | missing: sections appeared at once | restored for all six themes; reduced motion and `?motion=off` skip it; a jump to the bottom reveals everything above the screen; the page is fully visible with JavaScript off | `motion_check.mjs` |
| Count-up of the big stat numbers | `data-count` tween | missing | restored on the number only (never the card), ends on the exact original text | `motion_check.mjs` |
| Cursor highlight on cards | `data-glint`, hidden while scrolling | missing | restored (Springboard and Glass cards), not on touch screens | `motion_check.mjs` |
| Hero parallax and the `scrolling` flag | `data-parallax` | missing | restored (Glass glow layers) | `motion_check.mjs` |
| Chart hover (crosshair, dots, tooltip) | on the live charts | missing | on every line chart, with plain-language tooltips | `nav_check.mjs` |
| "Higher / Lower is better" badges | on stat cards | present | same | page text |
| Wide tables | scroll sideways, no hint | scroll sideways | scroll sideways, plus a soft edge shadow on the side that has more | `parity_check.mjs` |
| Table header stays visible | not on the live site either | no | no (not a regression) | n/a |
| Favicon, title, description | present | present | plus theme-color for light and dark and share tags | `parity_check.mjs` |
| 404 page | none on the live site | none | added, in the site look, with links to every page | `parity_check.mjs` |
| Print | none on the live site | none | prints one theme copy without the controls | `parity_check.mjs` |
| Selection colour, smooth anchors, safe-area insets, reduced-motion rules | in CSS | copied CSS | same | CSS parity count |
| Tap targets on a phone (44 px) | dark-mode switch 52x30, dock icons 40x50, rail rows 36 px | same as live | rail rows 44 px, dock icons 44 px wide, brand link 44 px, the switch keeps its look and gets a larger invisible hit area | `parity_check.mjs` |
| Live page states | loading, live, last prices, error | saved snapshot, with upgrade to live on a deployed host | same states; falls back to the snapshot with a clear message on any failure; only testable on the deployed site | by reading `site.js` |
| Scroll-to-top button | none on the live site | none | none (not a regression) | n/a |

Found and fixed while doing this: my first count-up flattened the stat cards to plain text (it animated the card, not the number); the check now also asserts that every card keeps its number, caption and badge. My first failsafe revealed every section after 4 seconds even for a reader still on the first screen; it now only reveals what is on or above the screen after a jump, or everything if the observer never reports.

Not testable locally: the live Upstox prices (need the deployed site and a market day).
