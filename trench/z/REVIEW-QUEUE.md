# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #1929 | 42e22b037 | full | CSS custom properties (Codex, finished by Athena): case-sensitive names, cascade/layers before alias resolution, SVG var cascade layer-ordered, token budget; check: cycles invalidate only the cycle; WPT css-variables oracle on Chrome 148 (engine arms running on Aftermath) | PASS |
| 2 | #1936 | 1e93ce4af | full | Request headers per destination (Sec-Fetch-*, Accept) matching Chrome 148; Sec-Fetch-Site recomputed on every redirect; none on plain http; check: CSRF-relevant redirect values, page-set headers never overwritten, board movers (servers may answer differently) | PASS |
| 3 | #1944 | 0a0b12100 | full | zstd decoding (ruzstd 0.9.1, 8 MiB window, capped) + Accept-Encoding "gzip, deflate, br, zstd"; batches WITH #1943 (take #1944 side of 3 conflicts); check: supply review, checksum divergence vs Chrome (being fixed), board movers judged on LIVE captures | PASS |
| 4 | #1943 | 52d623672 | full | Advertise br + transferred-bytes accounting (HAR bodySize = wire bytes, scripts/har_bytes.py); check: bytes report only, no decode change | PASS |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
