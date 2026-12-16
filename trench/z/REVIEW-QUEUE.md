# Review queue for Prometheus (full tier, R2 PASS, ordered)

Rules: PLAN-z.md, "Review flow" (Pete 2026-12-11). Prometheus takes the top 3 per hourly tick, posts one exchange line per verdict, then stops. Atlas keeps this list in order and removes each PR once it has a verdict.

| # | PR | head | tier | why first | R2 |
|---|----|------|------|-----------|----|
| 1 | #1944 | 768a61997 | full | zstd: delta since your CLEAR at 9838176e7 = a corrupt later frame (bad checksum / non-frame bytes) fails the body, truncation keeps earlier frames, per a committed Chrome 148 probe; gates batch 234's br/zstd pair | PASS 6367800297 |
| 2 | #1929 | 19f894866 | full | Height regression fixed (keywords exempt only for width/inline-size; fit-content()/calc-size()/anchor-size()/stretch dropped). CSS custom properties: your HOLD 6367247021 fixed (sizing keywords / fit-content / calc-size / anchor-size pass the var() size gate; width:var(--w) with --w:max-content = 88 as Chrome); red c3f5653c4 | PASS 6369768460 |
| 3 | #1949 | d96cd28fc | full | Talos: a panicked view never runs script again (timers, network, modules, execute_script, input, image/link listeners, load tail); fresh runtime on navigation clears it; frames retire with their page; engine 3312 pass / same 114 as develop | PASS 6368702400 |
| 4 | #1956 | 4f74f1b67 | full | Athena, first video PR: document.all as HTMLAllCollection with [[IsHTMLDDA]] (Annex B.3.6); YouTube results 23 -> 3699 chars on replay; check: only document.all carries the slot, === / Object.is / ?? unaffected | PASS 6368703181, delta PASS 6369676436 |
| 5 | #1960 | 5efc786c7 | full | gzip decodes only the first member (Chrome 148 probe: 4 tails all give the first member's 3607 bytes); one-line MultiGzDecoder -> GzDecoder | PASS 6369871486 |
| 6 | #1957 | c9d5d76c1 | full | Your HOLD fixed: downloads (get_streaming h2) have no ceiling, page fetches keep 512 MiB (re-R2 PASS 6372457586). Remote-crash fix: an untrusted Content-Length / chunk size no longer sizes an allocation (99999999999999 aborted the process); raw and decoded bodies capped at 512 MiB by default on h1/chunked/EOF/h2 | PASS 6369869023, delta PASS 6370182063 |
| 7 | #1958 | 6e8566bf1 | full | Talos: lazy re-parse mechanism, flag-OFF by default (verify + reparse modes); computed-key methods eager; flag-off inert; rustkit-js 385/0 in all modes | PASS 6370617198 |
| 8 | #1959 | 72c60f7bb | full | REPLAY-FIRST v2: gate A/B on one fixed recording set; candidate's REQUESTS (normalised URL + compared headers + body sha256; raw-URL set separately) measured vs develop's, any difference sends the site live; replay Referer computed against the original URL (rustkit-net); default ab_input=live until one side-by-side batch. Check: no path turns a real regression into a pass | PASS 6370642723 (after 4 rounds) |
| 9 | #1961 | 489328dc5 | full | Athena video PR 2: Web Worker threads get 16 MiB stack + native budget (Twitch: develop ABORTS the process on worker stack overflow, branch loads); worker cap 64 counts held + terminated-unfinished | PASS 6370618134, delta PASS 6372548992 |
| 10 | #1963 | cac5a79d5 | full | Athena video PR 3: HTMLVideoElement.poster reflection + poster sizes a video without media (Vimeo 268x0 -> 268x201 as Chrome 148) | PASS 6371564448, delta PASS 6372549272 |
| 11 | #1965 | fa3807e0d | full | CORS requests send Origin as Chrome 148 (cross-origin fetch, module scripts, fonts, script crossorigin); rustkit-net 135/0 | PASS 6373590182 |
| 12 | #1967 | 7dcdcd024 | full | <script crossorigin> -> cors mode + Origin; CORS-refused classic script fires error; cross-origin scripts without crossorigin stay muted | PASS 6373591499 |
| 13 | #1966 | 88d3c4145 | full | Media fetches: destination video/audio, no-cors, Accept */*, Accept-Encoding identity (Chrome 148 probe); shield classifies media as Media | PASS 6372521788 |
| 14 | #1964 | (head after should-fix) | full | Link/submit clicks carry their initiator (were sent as typed navigations: no Referer, wrong Sec-Fetch-Site/User); link rel=noreferrer/referrerpolicy honoured; forms ignore rel=noreferrer as Chrome | PASS 6373588773 |

Done today, no further review needed: #1879 (light, waived delta), #1880 (light), #1882 (R1+R2 at 94b3e8ecb; doc-only delta waived), #1881 batch (no composition R1 from now on).
