#!/usr/bin/env bash
# Print ready-to-paste MCP server configurations for other LLM suites,
# populated with your local hiwave-devtools and hiwave-macos paths.
#
# Usage:
#   ./scripts/install-mcp.sh [claude-code|claude-desktop|cursor|codex|gemini-cli|vscode|all]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
UMBRELLA_ROOT="$(cd "$PLUGIN_ROOT/.." && pwd)"
MCP_BIN="$PLUGIN_ROOT/bin/hiwave-devtools-mcp"

if [[ -n "${HIWAVE_REPO:-}" ]]; then
  REPO_PATH="$HIWAVE_REPO"
elif [[ -d "$UMBRELLA_ROOT/hiwave-macos" && -f "$UMBRELLA_ROOT/hiwave-macos/Cargo.toml" ]]; then
  REPO_PATH="$UMBRELLA_ROOT/hiwave-macos"
else
  REPO_PATH="$HOME/repos/hiwave-macos"
fi

TARGET="${1:-all}"

json_mcp_servers() {
  cat <<EOF
{
  "mcpServers": {
    "hiwave-devtools": {
      "command": "$MCP_BIN",
      "args": [],
      "env": {
        "HIWAVE_REPO": "$REPO_PATH"
      }
    }
  }
}
EOF
}

show_claude_code() {
  cat <<EOF
=== Claude Code ===
Run:
  claude mcp add --transport stdio hiwave-devtools --env HIWAVE_REPO="$REPO_PATH" -- "$MCP_BIN"

Or add to project .mcp.json:
$(json_mcp_servers)
EOF
}

show_claude_desktop() {
  cat <<EOF
=== Claude Desktop ===
Merge into ~/Library/Application Support/Claude/claude_desktop_config.json:
$(json_mcp_servers)
EOF
}

show_cursor() {
  cat <<EOF
=== Cursor ===
Merge into ~/.cursor/mcp.json (or project .cursor/mcp.json):
$(json_mcp_servers)
EOF
}

show_codex() {
  cat <<EOF
=== OpenAI Codex CLI ===
Append to ~/.codex/config.toml:
[mcp_servers.hiwave-devtools]
command = "$MCP_BIN"
args = []

[mcp_servers.hiwave-devtools.env]
HIWAVE_REPO = "$REPO_PATH"
EOF
}

show_gemini_cli() {
  cat <<EOF
=== Gemini CLI ===
Merge into ~/.gemini/settings.json:
$(json_mcp_servers)
EOF
}

show_vscode() {
  cat <<EOF
=== VS Code / GitHub Copilot ===
Merge into .vscode/mcp.json:
{
  "servers": {
    "hiwave-devtools": {
      "type": "stdio",
      "command": "$MCP_BIN",
      "args": [],
      "env": {
        "HIWAVE_REPO": "$REPO_PATH"
      }
    }
  }
}
EOF
}

case "$TARGET" in
  claude-code)    show_claude_code ;;
  claude-desktop) show_claude_desktop ;;
  cursor)         show_cursor ;;
  codex)          show_codex ;;
  gemini-cli)     show_gemini_cli ;;
  vscode)         show_vscode ;;
  all)
    show_claude_code; echo ""
    show_claude_desktop; echo ""
    show_cursor; echo ""
    show_codex; echo ""
    show_gemini_cli; echo ""
    show_vscode
    ;;
  *)
    echo "Usage: $0 [claude-code|claude-desktop|cursor|codex|gemini-cli|vscode|all]" >&2
    exit 2
    ;;
esac
