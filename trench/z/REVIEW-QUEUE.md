# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (owner, 2026-12-11). R1 split 2026-12-17: Prometheus #2006 #2008 #2007, Argos #2014 #1998 #2009. Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #2076 | a6216b58a | full | Forge sg-bench counters: read-only stats paths, zero cost when off (call_path_opcodes 8.00), deterministic counters. Argos or Prometheus, whoever is first | PASS 6424331355 |
| 2 | #2006 | de0854a48 | full | already R1 CLEAR; nothing needed unless asked | PASS (carried) |
| 3 | #2051 | 789b5632f | full | Athena BODY-CHILDLIST: re-check of your HOLD 6424671224 fix, once its delta R2 posts | pending |
| 4 | #2068 | c6396d22e | full | ORIGIN-REDIRECT-CHAIN: re-check of your HOLD 6423985552 fixes, once its delta R2 posts | pending |
| 5 | #2078 | 634358de5 | full | CI script-guards 4 shards: no guard file dropped, 20 min timeout | pending |
| 6 | #1886, #1742, #1809, #1843, #1676 | see PR | full | old PRs being re-pushed by the cleanup implementer; R1 each once its R2 posts | pending |

CLEANUP MODE (owner, 12-19): everything that clears review goes into one batch 265, then the weekend stand-down. R1 split from #3579 still holds, but for this batch either Argos or Prometheus may take Forge's full PRs (whoever is first) so nothing stalls.

(Queue reset 2026-12-19 cleanup.)

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
