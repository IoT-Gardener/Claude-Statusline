#!/usr/bin/env bash
# Claude Code status line installer.
# Downloads statusline.py and wires it into ~/.claude/settings.json.

set -euo pipefail

# --- Config -------------------------------------------------------------------
# The raw URL the installer pulls statusline.py from. Override with
#     REPO_RAW=https://... bash install.sh
# when testing a branch or fork.
: "${REPO_RAW:=https://raw.githubusercontent.com/IoT-Gardener/Claude-Statusline/main}"

CLAUDE_DIR="$HOME/.claude"
TARGET="$CLAUDE_DIR/statusline.py"
SETTINGS="$CLAUDE_DIR/settings.json"

# --- Prereqs ------------------------------------------------------------------
command -v python3 >/dev/null 2>&1 || {
  echo "error: python3 is required but not found on PATH." >&2
  exit 1
}
command -v curl >/dev/null 2>&1 || {
  echo "error: curl is required but not found on PATH." >&2
  exit 1
}

mkdir -p "$CLAUDE_DIR"

# --- Download -----------------------------------------------------------------
echo "Downloading statusline.py..."
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
if ! curl -fsSL "$REPO_RAW/statusline.py" -o "$tmp"; then
  echo "error: download failed from $REPO_RAW/statusline.py" >&2
  exit 1
fi

if ! head -1 "$tmp" | grep -q '^#!.*python'; then
  echo "error: downloaded file does not look like a Python script." >&2
  exit 1
fi

mv "$tmp" "$TARGET"
chmod +x "$TARGET"
trap - EXIT

# --- Patch settings.json ------------------------------------------------------
# Merge the statusLine block into existing settings without clobbering other keys.
echo "Wiring into $SETTINGS..."
SETTINGS="$SETTINGS" python3 <<'PY'
import json, os, sys
path = os.environ["SETTINGS"]
cfg = {}
if os.path.exists(path):
    try:
        with open(path) as f:
            cfg = json.load(f) or {}
    except json.JSONDecodeError:
        print(f"warning: {path} is not valid JSON; leaving it alone and exiting.", file=sys.stderr)
        sys.exit(1)
cfg["statusLine"] = {
    "type": "command",
    "command": "sh -c 'exec \"$HOME/.claude/statusline.py\"'",
}
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w") as f:
    json.dump(cfg, f, indent=2)
    f.write("\n")
PY

echo
echo "Installed. Open a new Claude Code session to see the status line."
echo "Files:"
echo "  $TARGET"
echo "  $SETTINGS  (statusLine block added)"
