# HiWave DevTools (Antigravity Plugin + Universal MCP Server)

Agentic visual rendering debugging and browser automation for **HiWave**, powered by **RustKit** and the **Striped Gorilla** JavaScript engine.

Designed specifically to make **HiWave vs Chrome** rendering comparison fast, deterministic, and **screenshot-free by default**: instead of burning tokens taking repetitive screenshots, an agent gets exact stage-by-stage attribution (`DOM -> STYLE -> GEOMETRY -> PAINT`), RustKit CSS cascade provenance (winning vs overridden rules), display-list paint commands, and Striped Gorilla JS telemetry in one call.

## Prerequisites

1. Build HiWave's headless introspection binaries in `hiwave-macos`:
   ```bash
   cd /path/to/hiwave-macos
   cargo build -p parity-capture -p hiwave-mcp
   # Or for fast opt-level 3 measurement builds:
   cargo build --profile parity -p parity-capture -p hiwave-mcp
   ```
2. Install Playwright for the Chrome oracle (once):
   ```bash
   cd /path/to/hiwave-macos/tools/parity_oracle && npm ci
   ```
3. Python 3 (`pillow` optional, used only for opt-in PNG screenshots and box overlays).

## Install for Antigravity

Run the installer script from this directory:

```bash
./scripts/install-antigravity-plugin.sh /path/to/hiwave-macos
```

This installs the plugin bundle (`plugin.json`, `mcp_config.json`, `rules/AGENTS.md`, `skills/hiwave-devtools/`, `skills/hiwave-vs-chrome/`, `assets/logo.svg`, and the stdio MCP server) into `~/.gemini/config/plugins/hiwave-devtools`.

## Use With Other LLM Suites (Universal MCP)

Run `./scripts/install-mcp.sh` to generate drop-in MCP configs populated with your local paths for:

- **Claude Code** (`claude mcp add --transport stdio hiwave-devtools ...`)
- **Claude Desktop** (`claude_desktop_config.json` — template in `clients/claude-desktop.json`)
- **Cursor** (`.cursor/mcp.json` — template in `clients/cursor.json`)
- **OpenAI Codex CLI** (`~/.codex/config.toml` — template in `clients/codex.toml`)
- **Gemini CLI** (`~/.gemini/settings.json` — template in `clients/gemini-cli.json`)
- **VS Code / GitHub Copilot** (`.vscode/mcp.json` — template in `clients/vscode.json`)

## MCP Tools (14)

| Tool | Purpose |
|---|---|
| `hiwave_compare_chrome` | **One-call screenshot-free diff** of HiWave vs pinned Chrome 148 across `DOM`, `STYLE`, `GEOMETRY`, and `PAINT` (`first_innermost`, top roots by area, exact `dx/dy/dw/dh` & style diffs, Striped Gorilla JS errors, automatic RustKit CSS cascade hints). |
| `hiwave_open` | Load a `url`, local `path`, or inline `html` in HiWave (RustKit + Striped Gorilla JS) and capture structured diagnostics, layout, display list, page report, and console telemetry without screenshots. |
| `hiwave_inspect_element` | Inspect any element by CSS selector or `(x, y)` viewport point, including side-by-side Chrome box/style deltas if compared. |
| `hiwave_style_cascade` | Query RustKit's cascade recorder for winning CSS rule, specificity, origin, and every overridden declaration. |
| `hiwave_layout_tree` | Query a context-safe, filtered/pruned layout box tree (`selector`, `tag`, `min_width`, `max_depth`, `max_nodes`). |
| `hiwave_display_list` | Inspect filtered paint commands (`op`, `region`, `text_contains`) including text glyph `advances`, rects, colors, gradients, and paint order. |
| `hiwave_page_report` | Deterministic `hiwave-page-report/1` diagnosis (covering overlays, viewport bands, empty painted boxes, overlaps, ranked causes). |
| `hiwave_console` | Striped Gorilla JS console logs, uncaught exceptions, unhandled rejections, unsupported Web APIs, and network failures. |
| `hiwave_run_actions` | Drive `click`, `hover`, `key`, `scroll`, `resize`, `wait`, `live`, and Striped Gorilla `eval` actions. |
| `hiwave_diff_case` | Run deterministic stage diff (`layout` / `display_list`) against `crates/hiwave-mcp/cases/`. |
| `hiwave_screenshot` | **Opt-in** PNG export (supports `crop`, `compare_chrome` 3-panel diff + pixel %, and `include_overlay` red/blue boxes). |
| `hiwave_launch_app` | Launch the visible macOS HiWave desktop browser app. |
| `hiwave_build` | Rebuild `parity-capture` / `hiwave-mcp` after RustKit or Striped Gorilla edits and recycle the session. |
| `hiwave_status` | Verify repo path, binaries, pinned Chrome 148 oracle, and open session state. |

## Environment Variables

- `HIWAVE_REPO`: Path to `hiwave-macos` checkout (auto-detects sibling `../hiwave-macos` or `~/repos/hiwave-macos` if unset)
- `PARITY_CHROME_PATH`: Override pinned Chrome for Testing binary (auto-detected if omitted)
- `HIWAVE_PARITY_CAPTURE_BIN` / `HIWAVE_MCP_BIN` / `HIWAVE_APP_BIN`: Override built binary paths
- `HIWAVE_PYTHON` / `HIWAVE_NODE`: Override Python 3 or Node.js executables

## Running Self-Tests

```bash
HIWAVE_REPO=/path/to/hiwave-macos python3 tests/test_server.py
```
