# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #1929 | 42e22b037 | full | CSS custom properties (Codex, finished by Athena): case-sensitive names, cascade/layers before alias resolution, SVG var cascade layer-ordered, token budget; check: cycles invalidate only the cycle; WPT css-variables oracle on Chrome 148 (engine arms running on Aftermath) | PASS |
| 2 | #1936 | 307f36cd4 | full | Request headers per destination (Sec-Fetch-*, Accept) matching Chrome 148; Sec-Fetch-Site recomputed on every redirect; none on plain http; check: CSRF-relevant redirect values, page-set headers never overwritten, board movers (servers may answer differently) (re-R2 6366000940 after R1 HOLD: fetch/XHR hop chain + replay Site fixed) | PASS |
| 3 | #1944 | 9838176e7 | full | zstd decoding (ruzstd 0.9.1, 8 MiB window, capped) + Accept-Encoding "gzip, deflate, br, zstd"; batches WITH #1943 (take #1944 side of 3 conflicts); check: supply review, checksum now verified like Chrome, br/zstd only to trustworthy URLs (re-R2 6366002183), board movers judged on LIVE captures | PASS |
| 4 | #1943 | 52d623672 | full | Advertise br + transferred-bytes accounting (HAR bodySize = wire bytes, scripts/har_bytes.py); check: bytes report only, no decode change | PASS |
| 5 | #1942 | 9e5d4082a | full | Athena: labeled-continue hang (a: b: for continue a re-ran the initialiser forever) + test262.py kills a silent runner; check: label sets of every loop kind, block-wrapped label still a SyntaxError | PASS |
| 6 | #1935 | e8a0a3f84 | full | Talos (from Codex): one wrapped quad per repeating background/mask (21,600 tiles -> 2 quads); check: phase incl. round, Space per-tile, bind groups capped and freed, masks | PASS |
| 7 | #1938 | 468a5505f | full | Talos (from Codex): canvas drawImage negative extents normalized, imageSmoothingEnabled=false nearest, snapshot on write; 14 Chrome-148 cases | PASS |
| 8 | #1931 | 2bdb2558d | full | Talos: wasm host panic stashed, wasmi unwinds, resume_unwind to the engine boundary; page script never sees it | PASS |
| 9 | #1946 | 971b6a55a | full | *.localhost, 127/8, file: trustworthy for client hints / fetch metadata / encoding (matches Chrome probe); plus *.localhost always resolves to loopback (re-R2 6366322240); check: secure-context and cookie Secure not widened | PASS |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
