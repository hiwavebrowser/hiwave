# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (owner, 2026-12-11). R1 split 2026-12-17: Prometheus #2006 #2008 #2007, Argos #2014 #1998 #2009. Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #2006 | afbe5ff2a | full | Athena MM-COUNT-CHANGE-FRAMES: script write that reveals boxes restyles only the revealed subtree and splices it (default on); Multiply count-raise frame 656 -> 106 restyled; verify mode over the headless suite shows no splice/full-build difference; check the refusal list (lists, ::first-line, display:contents, radio groups) and that the splice can never leave stale geometry | PASS 6396602792 |
| 2 | #2008 | 6c4b20390 | full | META-REFERRER-STICKY: <meta name=referrer> policy stored per document when a valid meta is connected or changes, never reverted on removal, last set wins (Chrome 148 data in PR); both readers use it | PASS 6397530514 |
| 3 | #2007 | e4aabc21f | full | Test cadence + trend rule (owner approved the policy): RS-PAIR only when needed (fails closed on unreadable/short A/B tables), rw_set=auto (full real-window only for app/input code, derived from lib.rs call graph, fails closed), app suite once per batch, trend.py fires only on multi-landing declines; review the implementation, not the policy | PASS 6397716097 |
| 4 | #2009 | d3ec5d0ac | full | CI runner hook into repo + starvation priority: a timed run waiting 20+ min on gate.handed makes new CI jobs yield (ci.yield marker the gate ignores); holder must predate the marker (pid reuse); deadlock walk is a test | PASS 6397798809 |
| 5 | #1998 | 38a4a039c | full | REPLAY-REFERER-BASE: replay redirects follow Chrome 148 method rules (301/302/303 POST->GET without body; 307/308 keep method/body); Origin kept on the redirected GET only in CORS mode (16 Chrome form rows + fetch rows in docs/diagnostics); live client and replay share redirect_request | PASS 6398366306 |
| 6 | #2014 | aa4b8e9bc | full | SG0 skeleton (Talos): sg-engine Engine trait (one engine = one run), sg-shell + tools/sg/node_shell.js with identical output contract (entries as JSON array, jobs drained, end in a closure), empty sg-* crates; probes identical on both shells | PASS 6398499898 |
| 7 | #2019 | 2865774c1 | full | MM fix 3 slice 1 (Athena): script-restyle repaint finds each written root's box via a per-call path map instead of a whole-tree search; check the map is per-call only and the wrong box can't be repainted. ARGOS (after #2009) | PASS 6400942677 |

(Queue reset 2026-12-17: earlier rows all landed.)

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
