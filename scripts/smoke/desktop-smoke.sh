#!/usr/bin/env bash
# Wrapper: the script itself is package data of kmp_mcp (kmp_mcp/scripts/smoke/desktop-smoke.sh).
. "$(dirname "$0")/../root.sh" || exit 2
export KMP_AGENTS_ROOT="${KMP_AGENTS_ROOT:-$HARNESS_ROOT}"
exec bash "$HARNESS_ROOT/kmp_mcp/scripts/smoke/desktop-smoke.sh" "$@"
