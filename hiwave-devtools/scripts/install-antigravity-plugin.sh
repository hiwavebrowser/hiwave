#!/usr/bin/env bash
# Install the HiWave DevTools Antigravity plugin into ~/.gemini/config/plugins/hiwave-devtools
# and stamp machine-local paths into mcp_config.json.
#
# Usage:
#   ./scripts/install-antigravity-plugin.sh [PATH_TO_HIWAVE_MACOS]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
UMBRELLA_ROOT="$(cd "$SRC_ROOT/.." && pwd)"
DEST_ROOT="$HOME/.gemini/config/plugins/hiwave-devtools"

if [[ -n "${1:-}" ]]; then
  HIWAVE_REPO="$(cd "$1" && pwd)"
elif [[ -n "${HIWAVE_REPO:-}" && -d "$HIWAVE_REPO" ]]; then
  HIWAVE_REPO="$(cd "$HIWAVE_REPO" && pwd)"
elif [[ -d "$HOME/repos/hiwave-macos" && -f "$HOME/repos/hiwave-macos/Cargo.toml" ]]; then
  HIWAVE_REPO="$HOME/repos/hiwave-macos"
elif [[ -d "$UMBRELLA_ROOT/hiwave-macos" && -f "$UMBRELLA_ROOT/hiwave-macos/Cargo.toml" ]]; then
  HIWAVE_REPO="$UMBRELLA_ROOT/hiwave-macos"
else
  HIWAVE_REPO="$HOME/repos/hiwave-macos"
fi

mkdir -p "$DEST_ROOT"
cp -R "$SRC_ROOT/plugin.json" \
      "$SRC_ROOT/README.md" \
      "$SRC_ROOT/assets" \
      "$SRC_ROOT/bin" \
      "$SRC_ROOT/mcp" \
      "$SRC_ROOT/rules" \
      "$SRC_ROOT/skills" \
      "$SRC_ROOT/clients" \
      "$SRC_ROOT/scripts" \
      "$SRC_ROOT/tests" \
      "$DEST_ROOT/"

chmod +x "$DEST_ROOT/bin/hiwave-devtools-mcp" \
         "$DEST_ROOT/mcp/server.py" \
         "$DEST_ROOT/scripts/install-mcp.sh" \
         "$DEST_ROOT/scripts/install-antigravity-plugin.sh" \
         "$DEST_ROOT/tests/test_server.py"

cat > "$DEST_ROOT/mcp_config.json" <<EOF
{
  "mcpServers": {
    "hiwave-devtools": {
      "command": "$DEST_ROOT/bin/hiwave-devtools-mcp",
      "args": [],
      "env": {
        "HIWAVE_REPO": "$HIWAVE_REPO"
      }
    }
  }
}
EOF

echo "Installed HiWave DevTools Antigravity plugin to: $DEST_ROOT"
echo "Configured HIWAVE_REPO=$HIWAVE_REPO"
echo "Run self-test: python3 \"$DEST_ROOT/tests/test_server.py\""
