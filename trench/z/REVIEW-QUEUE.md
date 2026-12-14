# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #1894 | 2f66d389a | full | Codex group C + panel-scroll splice (new head); re-gate running; check the bgsize_sweep edge column | PASS |
| 2 | #1867 | 8f2802ca1 | full | R1 predates a code fix; re-R1 at current head to rejoin the next batch | PASS |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
