# HiWave Visual Rendering & Introspection Rules

When testing, debugging, or comparing web rendering in HiWave (RustKit + Striped Gorilla JS):

1. **Introspect first — never spam screenshots.** Start with `hiwave_compare_chrome` (which compares HiWave against pinned Chrome 148 across `DOM -> STYLE -> GEOMETRY` in one call with zero screenshots). Only call `hiwave_screenshot` when all three stages agree (`roots == 0`, pointing to paint/rasterization) or the user explicitly asks to see a rendered image.
2. **Start at `first_innermost`, not `first`.** The literal first divergent element is often `html` or a wrapper whose height shifted because of a descendant. `first_innermost` points where the bug actually enters.
3. **Follow the 4-stage attribution order:**
   - **DOM divergence**: Check `hiwave_console` for Striped Gorilla JS exceptions, rejected promises, or unsupported Web APIs before inspecting HTML parsing.
   - **STYLE divergence**: Use `hiwave_style_cascade` (or `cascade_hints` from `hiwave_compare_chrome`) to inspect the winning rule, specificity, origin, and overridden declarations in RustKit.
   - **GEOMETRY divergence**: Use `hiwave_inspect_element` and `hiwave_layout_tree` (filtered by selector/tag/depth) to compare border/padding/content boxes and formatting context.
   - **PAINT divergence** (`DOM=STYLE=GEOMETRY=0` yet pixels differ): Inspect `hiwave_display_list` filtered by `region` or `op` (check paint order, rects, colors, gradients, and text glyph `advances`) before taking a single cropped `hiwave_screenshot`.
4. **Rebuild after Rust edits.** After modifying RustKit or Striped Gorilla crates in `~/repos/hiwave-macos`, call `hiwave_build` (or rebuild `parity-capture` / `hiwave-mcp`) so the MCP tools test your fresh code.
