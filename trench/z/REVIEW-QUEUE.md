# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 0 | #1887 Codex A+B (window scroll, single-pass layout, style caches) | 6ea924142 | full | visible: scroll + census2x; Pete's priority | R2 PASS (Claude) |
| 1 | #1738 web font face (CJK size) | Athena's latest | full | visible: text size on CJK pages | check R2 first |
| 2 | #1867 selector marks / form owner | Athena's latest | full | correctness vs Chrome (25 cases) | check R2 first |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
