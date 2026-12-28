---
name: hiwave-vs-chrome
description: Compare visual rendering between HiWave (RustKit + Striped Gorilla JS) and Chrome without excessive screenshots. Uses one-call structured DOM/STYLE/GEOMETRY/PAINT attribution to pinpoint the exact root cause of visual parity bugs.
---

# HiWave vs Chrome — Screenshot-Free Visual Rendering Parity Loop

Use this workflow whenever debugging why a page or fixture renders differently in HiWave compared to Chrome.

## Step 1: Run One-Call Structured Comparison

Call `hiwave_compare_chrome` with the target (`url`, `path`, or inline `html`):
```json
hiwave_compare_chrome({
  "path": "websuite/cases/card-grid/index.html",
  "width": 1280,
  "height": 800
})
```
For JS-driven pages or live URLs, set `"javascript": true` (default for URLs) and optionally `"live_ms": 500`.

This runs HiWave and pinned Chrome 148 **in parallel**, pairs every element, filters out cascading consequences, and returns:
- `summary.stage_counts`: `{ DOM, STYLE, GEOMETRY }` root counts
- `first_innermost`: the deepest root element where divergence enters (always start here!)
- `roots`: top divergence roots ranked by visual `affected_area` (`px²`) with exact Chrome vs HiWave values and `dx/dy/dw/dh` deltas
- `cascade_hints`: automatic RustKit winning vs overridden CSS rules for top `STYLE` roots
- `striped_gorilla`: JS script stats and console errors from the exact same load

**Zero screenshots are captured or sent.**

## Step 2: Branch by Divergence Stage

### Case A — `DOM` roots > 0 (missing/extra elements, wrong child count or text length)
1. Call `hiwave_console()` immediately. Most DOM divergences on modern pages come from a **Striped Gorilla JS** exception, unhandled rejection, or unsupported Web API that stopped hydration/rendering.
2. If console is clean, inspect the parent element via `hiwave_inspect_element` to check HTML parsing (`crates/rustkit-html` / `crates/rustkit-dom`).

### Case B — `STYLE` roots > 0 (computed CSS property differs)
1. Read `cascade_hints` from the `hiwave_compare_chrome` result, or call:
   `hiwave_style_cascade({ "selector": "<simple-selector>", "properties": ["<prop>"] })`
2. Distinguish the three failure modes immediately:
   - Rule never appeared in `declared` -> CSS parser or selector matcher dropped it (`crates/rustkit-cssparser` / `crates/rustkit-engine`).
   - Rule appeared in `overridden` when it should have won -> specificity, source order, or `!important` cascade bug.
   - Rule won with the right value but `computed` differs -> value resolution / inheritance / shorthand expansion bug (`crates/rustkit-css`).

### Case C — `GEOMETRY` roots > 0 (DOM & STYLE match, box differs by > `threshold_px`)
1. Check `first_innermost.formatting_context` (`block`, `inline`, `flex item`, `grid item`, `abspos`, `table cell`, etc.) and `dx/dy/dw/dh`.
2. Call `hiwave_inspect_element({ "selector": first_innermost.oracle_key })` to compare border/padding/content boxes and full computed style side by side with Chrome.
3. Call `hiwave_layout_tree({ "selector": "<leaf>", "max_depth": 3 })` to inspect sibling/child boxes in `crates/rustkit-layout`.

### Case D — `DOM = 0, STYLE = 0, GEOMETRY = 0` (records agree, but visual bug remains)
The bug is in **PAINT / RASTERIZATION** (`crates/rustkit-renderer`, `crates/rustkit-compositor`, `crates/rustkit-text`, `crates/rustkit-svg`):
1. Call `hiwave_display_list({ "region": { ... }, "limit": 50 })` around the suspect element's box.
2. Check paint order (`index`), fill/border rects, colors, gradients, clip push/pop balance, and text `advances` (advance contract).
3. Only if the display list looks correct, take **one** targeted visual verification:
   `hiwave_screenshot({ "crop": { ... }, "compare_chrome": true })`
   This gives you exact pixel-diff % and a single 3-panel side-by-side PNG (`HiWave | 4x Diff | Chrome`).

## Step 3: Verify the Fix

1. Write a minimal inline HTML repro (or run the original fixture/URL).
2. Rebuild with `hiwave_build({ "targets": ["parity-capture", "hiwave-mcp"] })`.
3. Re-run `hiwave_compare_chrome(...)` and confirm `summary.roots` drops to `0` (or the target root disappears) with zero regressions!
