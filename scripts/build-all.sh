#!/usr/bin/env bash
# Build/test all five projects. Wrapper around `kmp-tools build-all` (the commands are in kmp_tools/core.py).
# Usage: scripts/build-all.sh [--propagate]
. "$(dirname "$0")/root.sh" || exit 2
export KMP_AGENTS_ROOT="${KMP_AGENTS_ROOT:-$HARNESS_ROOT}"
CLI="$HARNESS_ROOT/.venv/bin/kmp-tools"
[ -x "$CLI" ] || { echo "build-all.sh needs the Python environment: run 'uv sync' in $HARNESS_ROOT" >&2; exit 2; }
exec "$CLI" build-all "$@"
