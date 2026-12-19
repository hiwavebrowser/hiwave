# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (owner, 2026-12-11). R1 split 2026-12-17: Prometheus #2006 #2008 #2007, Argos #2014 #1998 #2009. Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #2049 | 483d2565b | full | Forge `using` disposal: R1 RE-CHECK of delta only (opcode fix 77d42ccba restores call_path_opcodes 8.00 + develop merge); your 7 for-head forms match node+spec; test262 +63/0 lost; rustkit-js 401/0 | PASS 6422901180 |
| 2 | #1986 | cf7c72221 | full | Talos INTL-ON: ICU data on (owner accepted +15 MB); intl402 2569 -> 2673 with shim, 0 lost; engine-start default-locale test; 32 web_intl tests | PASS 6421588202 |
| 3 | #2068 | 24be0c871 | full | ORIGIN-REDIRECT-CHAIN: OriginChain tainting per Fetch (cross sticky, hop taints); check the batch compares redirect chains on every replay arm | PASS 6421876088 |

(Queue reset 2026-12-19: earlier rows all landed.)

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
