# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 2 | #1902 | b2eb3fea0 | full | Codex CSS cascade order; check: after a link href change, does Chrome 148 keep the old sheet until the new one loads (we drop it at once)? | PASS |
| 1 | #1900 | 298313901 | full | #1894 panel follow-ups (no flat copy per present, shared 128 cap) | PASS |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
