# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #1894 | 2f66d389a | full | Codex group C + panel-scroll splice (new head); re-gate GREEN vs bank220, replay 0/196, bgsize edge = timing (identical at pinned times) | PASS |
| 2 | #1896 | 0d97b721d | full | test262 +222 (fromAsync, isError, pause un-gated from boa experimental) | PASS |
| 3 | #1899 | c67155405 | full | test262 +57 symbols as weak keys; symbol keys held strongly (documented) | PASS |
| 4 | #1898 | fb1783906 | full | bench counters hook, off by default; check no page-visible surface when off | PASS |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
