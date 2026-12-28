---
name: hiwave-devtools
description: Drive the HiWave browser (RustKit + Striped Gorilla JS) via the hiwave-devtools MCP server to open pages, inspect DOM/styles/layout/display-list, read Striped Gorilla JS console telemetry, run actions, rebuild binaries, or launch the macOS HiWave desktop app.
---

# HiWave DevTools Workflow

Use the `hiwave-devtools` MCP server to inspect and drive HiWave directly without taking repetitive screenshots.

## 1. Check Readiness

Call `hiwave_status` if you are unsure whether `parity-capture`, `hiwave-mcp`, or pinned Chrome 148 are built and ready.
If a binary is missing or stale after Rust edits, call:
```json
hiwave_build({ "targets": ["parity-capture", "hiwave-mcp"], "profile": "dev" })
```
Use `"profile": "parity"` when you want fast opt-level 3 measurement builds.

## 2. Open a Page (Screenshot-Free)

Call `hiwave_open` with exactly one of:
- `url`: live or local HTTP(S) URL (Striped Gorilla JS is ON by default)
- `path`: local HTML file path (relative to `~/repos/hiwave-macos` or absolute; pass `"javascript": true` to run inline scripts in Striped Gorilla)
- `html`: inline HTML repro snippet

Optional flags: `width`, `height`, `scale`, `live_ms` (run timers/RAF/observers), `shield`, `animations`.

`hiwave_open` returns element count, layout stats, Striped Gorilla `script_stats`, `console_error_count`, and `page_report_summary` — zero images.

## 3. Drill Into Engine Internals

Pick the right structured tool instead of guessing from pixels:
- **`hiwave_inspect_element({ selector })` or `hiwave_inspect_element({ x, y })`**: full `hiwave-element-diagnostics/1` record (identity, tree, computed styles, border/padding/content boxes, clip/opacity) + direct Chrome diff if `hiwave_compare_chrome` was run.
- **`hiwave_style_cascade({ selector, properties })`**: RustKit cascade provenance — computed values plus the **winning rule** (selector, specificity, origin) and **every overridden declaration**. Accepts simple selectors (`tag`, `.class`, `#id`, `tag.class`).
- **`hiwave_layout_tree({ selector, tag, max_depth, max_nodes })`**: filtered/pruned layout box tree.
- **`hiwave_display_list({ op, region, text_contains, limit })`**: flat, paint-ordered commands (`solid_color`, `text` with glyph `advances`, `linear_gradient`, `image`, clips).
- **`hiwave_page_report()`**: ranked "most likely visual cause" diagnosis (covering overlays, empty painted boxes, overlapping boxes, overflow-right boxes).
- **`hiwave_console({ level, limit })`**: Striped Gorilla JS logs, uncaught exceptions, unhandled rejections, unsupported Web API counts, network failures.
- **`hiwave_run_actions({ actions })`**: click, hover, key, scroll, resize, wait, live-pump, or Striped Gorilla `eval` (`{"type":"eval","text":"..."}`), refreshing all structured diagnostics.
- **`hiwave_diff_case({ case, stage, reference })`**: deterministic check against `crates/hiwave-mcp/cases/` (e.g. `hero`, `important-width`).

## 4. Opt-In Visual Inspection or Desktop Launch

- **`hiwave_screenshot({ crop, compare_chrome, include_overlay })`**: call ONLY when needed (e.g. paint/rasterization bug or user asks for visual proof). Prefer `crop` on the divergent element's box or `include_overlay: true` for a single red(HiWave)/blue(Chrome) box overlay.
- **`hiwave_launch_app({ url })`**: opens the real visible macOS HiWave desktop browser when a human wants to view/interact with it.
