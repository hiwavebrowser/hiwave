# Archived unreviewed branches (2026-12-19)

Never-PR'd fix/* branches last committed 2026-12-07. Archived as tags and the branches deleted in the 12-19 backlog triage. They may be real fixes that never went up for review; to be looked at Monday.

Format: archive tag | ahead_by vs develop | last commit subject

- `archive/fix/abspos-percent-width-base` | 3 | Merge commit '79934832e2de7d12cf8da02c65baa1964bf3ec02' into HEAD
- `archive/fix/block-percent-margin-collapse` | 2 | fix(layout): a percentage margin collapsing through its parent keeps its own base (BLOCK-PERCENT-MARGIN-COLLAPSE)
- `archive/fix/broken-image-alt-fallback` | 4 | Merge remote-tracking branch 'origin/develop' into fix/broken-image-alt-fallback
- `archive/fix/button-label-one-run` | 2 | fix(renderer): centre a button label on the control run it is painted at
- `archive/fix/clip-path-parse-strict` | 3 | test: register clip_path_parse_strict_tests at its alphabetical place
- `archive/fix/container-props-cssom` | 4 | fix(bindings): 'in getComputedStyle' is true only for properties the engine applies
- `archive/fix/css-supports-container` | 4 | fix(css): @supports checks container values with the engine's grammar (CSS-SUPPORTS-CONTAINER)
- `archive/fix/element-diff-broken-image-flag` | 2 | element_diff: count movers displaced by a broken image apart
- `archive/fix/fallback-weight` | 6 | fix(text): match a fallback face at the requested CSS weight (FALLBACK-WEIGHT-500)
- `archive/fix/flex-content-max-height` | 2 | fix(flex): a column item's content height honours a descendant's max-height
- `archive/fix/flex-percent-margin-base` | 2 | fix(layout): a flex item's percentage margins resolve against the container width (FLEX-PERCENT-MARGIN-BASE)
- `archive/fix/flex-wrap-reverse-rows` | 2 | fix(flex): wrap-reverse places lines and items from the cross-end
- `archive/fix/grid-item-percent-min-max-width` | 2 | fix(layout): a grid item's percentage min-width and max-width bound it (GRID-ITEM-PERCENT-MIN-MAX-WIDTH)
- `archive/fix/grid-percent-min-height-row` | 5 | fix(layout): stretch a grid's auto rows to a percentage min-height (GRID-PERCENT-MIN-HEIGHT-ROW)
- `archive/fix/inline-block-baseline-scroll-container` | 2 | fix(layout): an inline-block's baseline skips lines inside a scroll container
- `archive/fix/kana-fallback-advance` | 2 | fix: a cascade fallback face takes opsz at its font size (KANA-FALLBACK-ADVANCE)
- `archive/fix/keyframes-inherit` | 2 | fix: animated font-size and custom properties reach descendants (KEYFRAMES-FONT-SIZE-EM)
- `archive/fix/late-sheet-fontface-fetch` | 6 | fix(fonts): fetch @font-face files declared after the font phase (LATE-SHEET-FONTFACE-FETCH)
- `archive/fix/named-family-match` | 8 | fix(text): match a named family over AppKit's members, as Chrome does (NAMED-FAMILY-MATCH)
- `archive/fix/offscreen-animation-frame` | 3 | fix(engine): the select popup goes on a list that paints the boxes as they are now (F1)
- `archive/fix/pingfang-variable-master` | 4 | fix: named variable faces are built from their font file (PINGFANG-VARIABLE-MASTER)
- `archive/fix/realsite-har-repo-server` | 2 | fix(tools): replay through this checkout's tools/replay/server.py
- `archive/fix/slotchange-event` | 2 | fix(bindings): fire slotchange when a slot's assigned nodes change (SLOTCHANGE-EVENT)
- `archive/fix/svg-use-external` | 3 | docs(svg): SVG-USE-EXTERNAL design note and chatgpt replay measurement
- `archive/fix/text-transform-edges` | 2 | fix(text): capitalize titlecases at Chrome's word starts; controls take the final sigma
- `archive/fix/webfont-weight-first-loaded` | 4 | fix(fonts): swap in a web font that arrives after the budget, per font-display
- `archive/fix/worker-atob-btoa` | 5 | test: register worker_globals_tests at its alphabetical place
- `archive/fix/worker-global-scope-classes` | 2 | fix(worker): the dedicated worker's scope is a DedicatedWorkerGlobalScope (WORKER-ANY-TIMEOUT)
- `archive/fix/ws-signup-field-box` | 3 | test: register column_item_clamp_abspos_tests at its alphabetical place
- `archive/fix/xhtml-cdata-style` | 3 | fix(dom): read XHTML style and script text as XML; head whitespace stays the head's (XHTML-CDATA-STYLE)
- live_turn_budget_tests::a_callback_that_does_not_end_is_stopped_at_the_stop_not_the_allowance: wall-clock flake seen 12-19 on the #2068 head (passed 5/5 alone). Needs a deterministic red test / counter-based rewrite. Row for Monday.

## #1809 deferred (2026-12-19)
clr1809e: develop's idle_turn_retention test fails at f3dc8895b. The new `__a` arg arrays change the GC's garbage count, and the retention allowance scales with it. 6 unpushed commits in ~/Repos/.worktrees/clr-1809 (remote unchanged at 1b9b80894). Monday: rescale the allowance or avoid `__a` on host bookkeeping.

## #1742 note
R1 said Chrome gives 200x50; pinned Chrome 148 gives 100x50. The test pins tops and heights only. The width gap is its own row.

## Host-name leak (2026-12-19)
"busybee" (Forge/Pollux Windows host) is on public develop in docs/HIWAVE_MCP_PLAN.md:265 and docs/diagnostics/2026-10-06/ebay_and_top20_engine_diagnostics.md:3; the name guard misses it. Monday: scrub PR plus a guard blocklist entry. History rewrite is Pete's call (no force-push).
