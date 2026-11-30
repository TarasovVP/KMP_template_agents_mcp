#!/usr/bin/env bash
# Feed JSON to guard-paths.sh and check exit codes (0 = allow, 2 = deny). Exit 0 only if every case passes.
# Everything runs against a temporary harness: a copy of scripts/ next to empty project directories. So it needs no
# cloned projects, creates nothing in the real ones and leaves the real logs/hook-denials.jsonl alone.
set -u
HERE="$(cd "$(dirname "$0")" && pwd -P)"
command -v jq >/dev/null 2>&1 || command -v node >/dev/null 2>&1 || { echo "need jq or node to build test JSON"; exit 1; }

TMP="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT
ROOT="$TMP/some-harness"
for p in shared android ios desktop web; do mkdir -p "$ROOT/KMP_template_$p"; done
mkdir -p "$ROOT/KMP_template_shared/shared/src" "$TMP/outside"
cp -R "$HERE/.." "$ROOT/scripts"
HOOKS="$ROOT/scripts/hooks"
S="$ROOT/KMP_template_shared"; I="$ROOT/KMP_template_ios"
ln -s "$TMP/outside" "$S/link-out"                # symlink pointing outside the allowed dir
ln -s "$S/shared/src" "$S/link-in"                # symlink staying inside
ln -s "$ROOT" "$TMP/alias"                        # a second, symlinked way to reach the same root
DENY_LOG="$TMP/denials.jsonl"; : > "$DENY_LOG"; export HOOK_DENIAL_LOG="$DENY_LOG"

mkjson() {   # mkjson <tool> <key> <value> [cwd]
  if command -v jq >/dev/null 2>&1; then
    jq -nc --arg t "$1" --arg k "$2" --arg v "$3" --arg c "${4:-$ROOT}" '{tool_name:$t, cwd:$c, tool_input:{($k):$v}}'
  else
    node -e 'console.log(JSON.stringify({tool_name:process.argv[1],cwd:process.argv[4],tool_input:{[process.argv[2]]:process.argv[3]}}))' "$1" "$2" "$3" "${4:-$ROOT}"
  fi
}

pass=0; fail=0
ok()  { pass=$((pass + 1)); printf 'ok    %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf 'FAIL  %s\n' "$1"; }
check() {   # check <expected-exit> <label> <json> <allowed-dir>
  local err got
  err="$(printf '%s' "$3" | "$HOOKS/guard-paths.sh" "$4" 2>&1 >/dev/null)"; got=$?
  if [ "$got" -eq "$1" ]; then ok "$(printf '%-52s exit=%s' "$2" "$got")"; else bad "$(printf '%-52s want=%s got=%s  %s' "$2" "$1" "$got" "$err")"; fi
}

echo "--- guard-paths.sh KMP_template_shared"
G=KMP_template_shared
check 0 "Edit inside shared"                      "$(mkjson Edit file_path "$S/shared/src/commonMain/X.kt")" $G
check 0 "Write new file in new dir inside shared" "$(mkjson Write file_path "$S/shared/src/newdir/deep/Y.kt")" $G
check 0 "relative path + cwd=shared"              "$(mkjson Edit file_path "shared/src/X.kt" "$S")" $G
check 0 "NotebookEdit inside shared"              "$(mkjson NotebookEdit notebook_path "$S/n.ipynb")" $G
check 0 "symlink staying inside shared"           "$(mkjson Edit file_path "$S/link-in/commonMain/X.kt")" $G
check 0 "../ that stays inside shared"            "$(mkjson Edit file_path "$S/shared/../shared/src/X.kt")" $G
check 2 "Edit in ios repo"                        "$(mkjson Edit file_path "$I/KMP_template_ios/ContentView.swift")" $G
check 2 "Write a git hook in shared"              "$(mkjson Write file_path "$S/.git/hooks/pre-commit")" $G
check 2 "Edit .git/config in shared"              "$(mkjson Edit file_path "$S/.git/config")" $G
check 2 "relative .git path + cwd=shared"         "$(mkjson Write file_path ".git/hooks/post-checkout" "$S")" $G
check 2 ".git reached through ../"                "$(mkjson Write file_path "$S/shared/../.git/config")" $G
check 2 ".git inside a nested directory"          "$(mkjson Write file_path "$S/shared/src/.git/config")" $G
check 2 "a file named .git (worktree pointer)"    "$(mkjson Write file_path "$S/.git")" $G
check 0 ".gitignore is not .git"                  "$(mkjson Write file_path "$S/.gitignore")" $G
check 0 "directory named like .github"            "$(mkjson Write file_path "$S/.github/workflows/ci.yml")" $G
check 2 "../ escape to ios"                       "$(mkjson Edit file_path "$S/../KMP_template_ios/x")" $G
check 2 "../ escape to /etc"                      "$(mkjson Write file_path "$S/../../../../../../../../etc/hosts")" $G
check 2 "symlink pointing outside"                "$(mkjson Write file_path "$S/link-out/evil.txt")" $G
check 2 "relative path + cwd=harness root"        "$(mkjson Edit file_path "shared/src/X.kt" "$ROOT")" $G
check 2 "sibling dir with same prefix"            "$(mkjson Edit file_path "${S}_evil/x")" $G
check 2 "scripts/ of the harness"                 "$(mkjson Edit file_path "$ROOT/scripts/build-all.sh")" $G
check 2 "NotebookEdit outside"                    "$(mkjson NotebookEdit notebook_path "/tmp/n.ipynb")" $G
check 2 "no path in tool_input"                   "$(mkjson Edit other value)" $G
check 2 "garbage stdin"                           "not json" $G
check 2 "allowed directory argument missing"      "$(mkjson Edit file_path "$S/x")" ""

echo "--- guard-paths.sh for ios, android, desktop, web"
for plat in ios android desktop web; do
  PD="$ROOT/KMP_template_$plat"
  case "$plat" in android) OTHER="$ROOT/KMP_template_web" ;; *) OTHER="$ROOT/KMP_template_android" ;; esac
  check 0 "$plat: edit inside own dir"            "$(mkjson Edit file_path "$PD/some/dir/File.x")" "KMP_template_$plat"
  check 2 "$plat: edit in another project"        "$(mkjson Edit file_path "$OTHER/some/File.x")" "KMP_template_$plat"
  check 2 "$plat: ../ escape"                     "$(mkjson Write file_path "$PD/../KMP_template_shared/x")" "KMP_template_$plat"
done

echo "--- the root comes from the script's own location"
root_of() { bash -c '. "$1" && printf %s "$HARNESS_ROOT"' _ "$1" 2>&1; }
expect_eq() { if [ "$2" = "$3" ]; then ok "$1"; else bad "$1 (want '$2', got '$3')"; fi; }
expect_eq "root.sh: root of the copy"           "$ROOT" "$(root_of "$ROOT/scripts/root.sh")"
expect_eq "root.sh: through a symlinked path"   "$ROOT" "$(root_of "$TMP/alias/scripts/root.sh")"
expect_eq "root.sh: environment cannot move it" "$ROOT" "$(HARNESS_ROOT=/etc HOME=/etc root_of "$ROOT/scripts/root.sh")"
HOOKS="$TMP/alias/scripts/hooks" check 0 "alias: edit inside its own shared" "$(mkjson Edit file_path "$S/shared/src/X.kt")" $G
HOOKS="$TMP/alias/scripts/hooks" check 2 "alias: edit outside shared"        "$(mkjson Edit file_path "$I/x")" $G
mkdir -p "$TMP/outside/KMP_template_shared"
HARNESS_ROOT="$TMP/outside" check 2 "environment does not widen the boundary" "$(mkjson Edit file_path "$TMP/outside/KMP_template_shared/x")" $G
msg="$(mkjson Edit file_path "$I/x" | "$HOOKS/guard-paths.sh" $G 2>&1 >/dev/null)"
case "$msg" in *"You may only edit inside $S."*"NOT_DONE"*) ok "denial names the real directory and NOT_DONE" ;; *) bad "denial message: $msg" ;; esac

echo "--- denial log"
: > "$DENY_LOG"
dlines() { wc -l < "$DENY_LOG" | tr -d ' '; }
check 0 "allowed call"                            "$(mkjson Edit file_path "$S/shared/src/X.kt")" $G
expect_eq "allowed call writes no line"         0 "$(dlines)"
check 2 "denied call"                             "$(mkjson Edit file_path "$I/x")" $G
expect_eq "denied call writes exactly one line" 1 "$(dlines)"
if command -v jq >/dev/null 2>&1; then
  if tail -n 1 "$DENY_LOG" | jq -e --arg t "$I/x" '.agent_type == "main" and .scope == "KMP_template_shared" and .tool_name == "Edit" and .target == $t and (.reason | length > 0) and (.ts | length > 0)' >/dev/null; then
    ok "line has agent_type, scope, tool_name, target, reason, ts"
  else bad "denial line content: $(tail -n 1 "$DENY_LOG")"; fi
  long="$(printf 'x%.0s' $(seq 1 500))"
  check 2 "denied call with a very long path"     "$(mkjson Edit file_path "$I/$long")" $G
  if [ "$(tail -n 1 "$DENY_LOG" | jq -r '.target | length')" -le 300 ]; then ok "target is cut to 300 characters"; else bad "target not cut"; fi
  mkjson Edit file_path "$I/x" | env -u HOOK_DENIAL_LOG "$HOOKS/guard-paths.sh" $G >/dev/null 2>&1
  if [ -s "$ROOT/logs/hook-denials.jsonl" ]; then ok "denial log goes to the root's logs/"; else bad "denial log goes to the root's logs/"; fi
else
  echo "skip  log content: jq is not installed, so the hook writes no log"
fi
HOOK_DENIAL_LOG=/dev/null/no/such/dir/log.jsonl check 2 "unwritable log: the denial still stands" "$(mkjson Edit file_path "$I/x")" $G

echo
echo "passed: $pass, failed: $fail"
[ "$fail" -eq 0 ]
