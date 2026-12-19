# kmp_mcp

A small MCP server that gives the agents typed tools instead of Bash. With no Bash, the whitelist is the tool list itself:
there is no command line to parse and nothing to work around.

```
kmp-mcp serve --root <harness> --role <orchestrator|shared|android|ios|desktop|web|all>
kmp-mcp build-all [--root <harness>] [--propagate]
```

The root comes from `--root`, else from `$KMP_AGENTS_ROOT`. A server process registers only its role's tools: an `ios`
server does not have `build_android` at all. [policy.py](../kmp_mcp/policy.py) is the single source of truth.

The role `all` has every tool and sees every repository. It is what this repository's [.mcp.json](../.mcp.json) runs: one
server for the whole team, with each agent's `tools:` list choosing from it. What that costs is listed under
[Limitations](../README.md#limitations) in the README. The per-role rules below describe a server started with that role.

## Tools by role

| Role | Tools |
|---|---|
| every role | `search(pattern, path)`, `list_files(path, glob)`, `git_status(repo)`, `git_diff(repo)`, `contract()`, `exported_api(platform, source)` |
| shared | `build_shared(task: assemble\|xcframework\|js)`, `smoke_web(mode: browser\|node)` |
| android | `build_android(target: assemble\|test)` |
| ios | `build_ios()` |
| desktop | `build_desktop()`, `smoke_desktop()` |
| web | `build_web()`, `npm_install_web()` (always `--ignore-scripts`), `smoke_web(mode)` |
| orchestrator | `propagate()`, `build_all()`, `commit(repo, paths, message)` |

`repo` is one of `harness, shared, android, ios, desktop, web`. `git_status` and `git_diff` accept only the role's own
repository, except for the orchestrator, which sees all six.

Reading is limited to the harness root. `search` and `list_files` skip build output and `node_modules` unless the path
points inside them. `search` returns at most 100 matches, `list_files` at most 500 files. `search` also silently skips
binary files and files over 2 MB.

`exported_api` reads what shared really exports: `platform` is `swift` (from `shared.h`) or `js` (from the `.d.ts`).
`source: consumed` (default) is what the app builds against; `source: built` is what shared last built, before
`propagate`. For `js` both are the same files, because web links to shared's build directory.

## Results

Every build and smoke tool, and `propagate`, returns:

```json
{"ok": false, "duration_s": 12.3, "log_path": ".../logs/<stamp>/ios.log",
 "errors": [{"file": "/.../ContentView.swift", "line": 11, "message": "value of type ..."}],
 "tail": "last 30 lines"}
```

One format for four toolchains: Kotlin `e: file:///…`, javac/Maven `[ERROR] /…java:[L,C]`, Swift/clang `…: error:`,
Vite/npm, and the smoke checks. At most 20 errors. When a Gradle build fails without a source error, the "What went
wrong" block is reported; a dependency missing in Maven's offline mode gets an explicit message. If nothing matches,
`errors` is empty and `tail` has to do. The full output is in `log_path`.

`build_all` returns `{ok, projects: [{name, ok, errors, log_path, duration_s}]}`; a failed project also has `tail`.
It runs the same commands as v1's `build-all.sh`, except that the iOS derived data is in `<root>/.build/ios-dd` instead
of `/tmp/kmp-ios-dd`. The single-platform tools run the commands of the v1 skills (for example `-quiet` for
`xcodebuild`). All of them are written down in [core.py](../kmp_mcp/core.py).

## Commit gate

In v1 "commit only on a green build" was a sentence in the orchestrator's prompt. Here `commit` refuses unless:

1. the last `build_all` was green;
2. all six repositories are as that run left them: same `HEAD`, index, tracked and untracked files, except untracked
   files under `.kotlin/` (the server's own commits update the entry of the committed repository, so several commits in
   a row work);
3. shared's build inputs are unchanged since the last successful `propagate`. This is by content, so committing shared
   does not require propagating again. A `propagate` run by hand through `scripts/propagate.sh` is not recorded.

`propagate` clears the green state: run `build_all` after it. The state is in `logs/mcp-state.json`.
`build_all` from the command line records it too.

`commit` takes explicit paths relative to the repository: no `.`, options, globs or pathspec magic, nothing outside the
repository, and never anything under `xcuserdata/` or `.idea/` (at any depth), nor under `logs/` or `.build/` at the root of the
harness repository (also checked for every file inside a directory you pass). A `logs/` directory deeper in a path, for
example `src/logs/LogScreen.kt`, is an ordinary name. Other staged files stay staged and are not committed. There are no push, reset or checkout tools.

## Denials

Every refusal, including a call to a tool the role does not have and an argument outside an enum, is appended to
`logs/hook-denials.jsonl` in the format of the v1 hooks, with `"source": "mcp"`. The message says what to do next:
agents put the need into `NOT_DONE`, the orchestrator tells the user.

## Long builds and client timeouts

**Calls longer than 2 minutes move to the background by default.** In Claude Code, an MCP call made by the main
conversation that runs for more than two minutes becomes a background task, and the model carries on before it has the
result. A full `propagate` or `build_all` takes longer than that, and the orchestrator is the main conversation. This
repository turns it off in [.claude/settings.json](../.claude/settings.json) with
`CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS=0`. There is no per-server setting, and the file's `env` applies once the folder is
trusted. According to the documentation, calls made by subagents are never moved to the background.

[.mcp.json](../.mcp.json) also sets `timeout` to 2 hours, which bounds one call and keeps the 30-minute idle limit from
cutting off a long build (this server sends no progress notifications), and `alwaysLoad`, which loads the server's
tools into context regardless of the tool search setting.

Other limits on the client side:

| Setting | Bounds | Default |
|---|---|---|
| `timeout` in the server's `.mcp.json` entry (ms) | wall clock of one call | unset |
| `MCP_TOOL_TIMEOUT` (ms) | wall clock of one call, all servers | very long |
| `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT` (ms, `0` off) | a stdio call with no response or progress | 30 minutes |
| `CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS` (ms, `0` off) | when a running call moves to the background | 2 minutes |

Checked with Claude Code 2.1.353 in non-interactive mode (`claude -p --agent`, with `CLAUDE_AUTO_BACKGROUND_TASKS=1`,
which that mode needs to background anything) and a stand-in server whose tool takes 20 s: with the threshold at 5000 ms
the call was moved to the background and the model answered without the result; with `0`, set the same way in the
project's `.claude/settings.json`, it waited. The same runs used `${CLAUDE_PROJECT_DIR:-.}` in the command, `timeout`,
`alwaysLoad` and a single MCP tool in the agent's `tools:`. An interactive session was not part of the check.

The values in the table are from the Claude Code documentation ([MCP](https://code.claude.com/docs/en/mcp),
[environment variables](https://code.claude.com/docs/en/env-vars)) for that version; they were not measured.

On the server side every build, smoke and `propagate` command has a 45 minute limit (`TIMEOUT_S` in `core.py`), after
which its process group is killed. Git commands run by the server have a 120 s limit (`GIT_TIMEOUT_S`).

## Limits

- The Kotlin, javac, Swift and smoke parsers and the Maven offline message are tested on hand-written lines, not on
  captured failures (see [tests/fixtures](../tests/fixtures/README.md)).
- The gate looks at git and shared's inputs. It does not see `~/.m2`, which the harnesses of this series share:
  another harness can replace `shared-android:1.0` or `shared-jvm:1.0` after your `propagate`.
- Ignored files are not part of the fingerprint.
- The fingerprint is taken before `build_all` starts, so an edit made while it runs is not counted as built and the
  gate asks for a new `build_all`. Run it only when no agent is still working, or the run is wasted.
- `exported_api` is a line-based reading of generated files, not a compiler front end. For `js` it understands only the
  flat form `export declare function name(...)`. A `.d.ts` with `export declare namespace a.b { ... }` or with class
  bodies is read wrongly: keywords such as `class` or `function` come out as member names and a dotted namespace is cut
  at its first dot. If shared starts exporting classes or packages to JS, check the `.d.ts` itself.
- If the server process is killed during a build, the build keeps running.

## Library versions

Checked against `mcp` 2.3.0 (`MCPServer`, which replaced `FastMCP` in 2.x; the server overrides `MCPServer.call_tool`
to log refusals; tools return `dict[str, Any]` to get structured output, except `git_status` and `git_diff`, which
return plain strings) on Python 3.12.
