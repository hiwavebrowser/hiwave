# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 2 | #1902 | d5c037e6f | full | Codex CSS cascade order (+ census-script anchor fix d5c037e6f, script-only, re-R2 waived); check: after a link href change, does Chrome 148 keep the old sheet until the new one loads (we drop it at once)? | PASS |
| 3 | #1903 | 2f90dc94a | full | Athena test262 escaped keywords in class bodies (+56); check: one-line `ge\u0074 *g(){}` rejected only by later semicolon check | PASS |
| 4 | #1904 | fbbc6109a | full | Athena Uint8Array base64/hex (+124); check: start+length unchecked add at base64.rs:263/279 (Athena may fold checked_add, test-free code delta -> re-R2) | PASS |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
