# Feature census, 2026-12 (input to RELEASE-1220)

WPT pin a24eb4e7 on wptserve loopback, same pages for both browsers. HiWave develop 226f0bf04 vs Chrome for Testing 148.0.7778.216, both run locally. Measured by ZeuzGb 12-07; testharness score = passing subtests / total (wpt_subtest_diff.py scores()). Reftests at 800x600, exact RGB or manifest fuzzy; "lenient" = within 0.5% of pixels. Crashes: 0 in both browsers across 2155 testharness pages and 2173 reftest renders. Real-site column: Argos (pending).

| Area | HiWave | Chrome 148 | Verdict for 12-20 |
|---|---|---|---|
| WebGL 1+2 | 0.1% (reftests 0/2) | 99.6% (2/2) | **Missing.** getContext('webgl') returns null by design; rustkit-webgl exists but isn't wired. First post-release target. |
| IndexedDB | 0.3% | 99.4% | **Missing.** indexedDB undefined; rustkit-idb exists but isn't wired. Real-site impact to be checked (web apps, offline storage). |
| Service workers + Cache API + push | 1.9% | 75.2% | **Missing.** No navigator.serviceWorker, no caches. |
| Workers | 9.7% (dedicated 14.9, shared 0, module 1.3) | 88.5% | **Known limitation.** Dedicated workers run, but results often never reach the page (WORKER-ANY-TIMEOUT row); SharedWorker missing. |
| Media (video/audio, MSE) | 14.5% (MSE 1.5) | 74.7% (MSE 79.3) | **Known limitation.** Basic playback via OS decoders; MediaSource missing (adaptive streaming sites); no DRM by decision. |
| Printing | 9.6% (@page CSSOM, window.print) | 94.4% | **Known limitation.** Print rendering itself unmeasured (no headless print path). |
| Writing-modes / vertical text | testharness 28.7%; reftests 7.2% exact / 21.6% lenient; without the CDATA pages 13.6 / 51.0% | 86.9%; 64.7 / 97.4%; 82.2 / 93.7% | **Partial.** Most of the reftest gap is the XHTML CDATA bug (789 of 1171 tests), not vertical text. Fair vertical-text number: 51% vs 94% lenient. |
| clip-path shapes | testharness 1.9% (interpolation 0/2948); reftests 22.4 / 38.8% | 97.5%; 84.3 / 89.2% | **Known limitation.** Static basic shapes partly; no clip-path animation; parsing accepts invalid values. Path clip branch (C8b) parked. |

## Correctness rows found by the census (before the 12-14 freeze where possible)
- XHTML-CDATA-STYLE: XHTML goes through the HTML parser, so `<![CDATA[` stays in the stylesheet text and kills the first rule. Hits 789 writing-modes reftests and real XHTML pages. atlas-impl2.
- WORKER-ANY-TIMEOUT: *.any.worker.html results never reach the page. atlas-impl2.
- CLIP-PATH-PARSE-STRICT: invalid clip-path values accepted in inline style.

## Re-runs
After XHTML-CDATA-STYLE lands, ZeuzGb re-runs the .xht reftests. Everything reruns from the lists in the census work dir on the Mac Studio.
