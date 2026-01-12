#!/bin/bash
# Wrapper script to run mx-action-ring with uv
# This allows running in development with uv while still using system python3-evdev

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Use uv if available, otherwise fall back to system python
if command -v uv &> /dev/null && [ -f "$SCRIPT_DIR/pyproject.toml" ]; then
    cd "$SCRIPT_DIR"
    uv run --with python3-evdev python bin/mx-action-ring.py "$@"
else
    python3 "$SCRIPT_DIR/bin/mx-action-ring.py" "$@"
fi
