# KMP agents, v2: through MCP

A team of Claude Code agents that changes a Kotlin Multiplatform module and its four consumers (Android, iOS, desktop,
web): an orchestrator and one agent per project. **No agent has a shell.** Everything goes through the typed tools of a
small MCP server written in Python ([kmp_mcp](docs/kmp_mcp.md)).

This is v2 of [KMP_template_agents](https://github.com/TarasovVP/KMP_template_agents) (v1), where the same agents had
Bash, restricted by hooks.

## What changed since v1

| | v1 | v2 |
|---|---|---|
| Acting | Bash, checked by `guard-bash.sh` | tools of the `kmp` MCP server |
| Whitelist | about 400 lines of shell tokenizer | the `tools:` line of each agent |
| Orchestrator | a hook that also fired inside subagents, with an `agent_id` workaround | no hooks: it has no Bash and no Edit |
| Edits | `guard-paths.sh` | `guard-paths.sh`: same check, the root is no longer hard-coded |
| Build results | console output | `{ok, errors[{file, line, message}], tail, log_path}` for all four toolchains |
| "Commit only on green" | a sentence in the prompt | `commit` refuses otherwise |
| Harness root | `~/kmp-agents`, hard-coded | wherever the repository is cloned |

The six agents keep their names, models, turn limits, workflow and report format. Each agent's `tools:` list is checked
against [kmp_mcp/policy.py](kmp_mcp/policy.py) by [a test](tests/test_agents.py), so the agent files and the server
cannot drift apart.

## How it fits together

```mermaid
flowchart LR
    U([you]) --> O[orchestrator]
    O -->|"Agent"| S[shared-agent]
    O -->|"Agent"| P[ios-, android-,<br>desktop-, web-agent]
    O -->|"propagate, build_all, commit"| K[[kmp MCP server]]
    S -->|"build_shared, smoke_web"| K
    P -->|"build_*, smoke_*"| K
    S -.->|"Edit/Write + guard-paths.sh"| R[(5 project repositories)]
    P -.->|"Edit/Write + guard-paths.sh"| R
    K --> T[Gradle, Xcode,<br>Maven, npm, git]
    T --> R
```

## Tools by role

| Agent | Model | Tools of the `kmp` server |
|---|---|---|
| every agent | | `search`, `list_files`, `git_status`, `git_diff`, `contract`, `exported_api` |
| orchestrator | opus | `propagate`, `build_all`, `commit` |
| shared-agent | opus | `build_shared`, `smoke_web` |
| ios-agent | sonnet | `build_ios` |
| android-agent | sonnet | `build_android` |
| desktop-agent | haiku | `build_desktop`, `smoke_desktop` |
| web-agent | haiku | `build_web`, `npm_install_web`, `smoke_web` |

Besides these, every agent has Read; the five executing agents have Edit and Write, limited to their own project; the
orchestrator can start those five agents. Arguments and results are described in [docs/kmp_mcp.md](docs/kmp_mcp.md).

## Requirements

macOS, Xcode, JDK 17, Maven, Node 18+, Android SDK, Python 3.10+ with [uv](https://docs.astral.sh/uv/), and Claude Code.
Checked with Claude Code 2.1.353, Python 3.12, uv 0.13.10 and `mcp` 2.3.0. (The hook reads its input with `jq` when
installed, otherwise with `node`; without `jq` it still blocks, but does not log the refusal.)

## Install

```
git clone https://github.com/TarasovVP/KMP_template_agents_mcp.git ~/kmp-agents-mcp
cd ~/kmp-agents-mcp
uv sync
scripts/clone-projects.sh
npm --prefix KMP_template_web install --ignore-scripts
scripts/build-all.sh --propagate
```

Any other directory works too. `clone-projects.sh` clones the five project repositories inside the harness root and
skips directories that already exist. The Android SDK is found through `ANDROID_HOME` (or `local.properties` in the
shared and Android projects).

## Run

From the harness root (the paths in [.mcp.json](.mcp.json) are relative to it):

```
claude --agent orchestrator
```

The first time, trust the folder and approve the `kmp` server. Trust matters:
[.claude/settings.json](.claude/settings.json) sets `CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS=0`, without which a `propagate`
or `build_all` longer than two minutes would move to the background and the orchestrator would carry on without the
result. `/mcp` shows whether the server is connected, and `scripts/usage-report.sh <session-id>` the tokens per agent.

By hand, without agents: `scripts/build-all.sh`, `scripts/propagate.sh`, `scripts/check-propagation.sh` (temporarily
edits shared and rebuilds everything).

Tests (no Xcode, Gradle, Maven, npm or cloned projects needed): `uv run pytest` and `scripts/hooks/test-guards.sh`.

## Limitations

**One server for the whole team.** All agents share one `kmp --role all` process, and a call does not say who made it:

- which agent gets which tool is decided by Claude Code from the `tools:` lists, not by the server;
- `git_status` and `git_diff` accept any repository from any agent (reading only);
- a refusal by the server is logged in `logs/hook-denials.jsonl` with the agent `unknown`;
- a call to a tool that is not in an agent's list is refused by Claude Code before it reaches the server, so it is not
  logged at all;
- a Claude Code session started in this directory *without* `--agent orchestrator` sees every tool, `commit` included
  (the commit gate still applies).

v3 of this series will run one server per role.

**Things v1 could do and v2 cannot**, because there is no tool for them: run `check-propagation.sh` or `test-guards.sh`
(do it yourself), build iOS in Release, run `mvn test`, read history with `git log` or `git show`, and `git restore` a
file.

**The tool boundary is not a sandbox.** `build_*`, `smoke_*`, `propagate` and `build_all` run files that the owning agent
may edit: Gradle scripts, the `scripts` of `package.json`, `pom.xml` plugins and Xcode build phases. Those run
arbitrary commands with your rights during a build, so an agent that edits them can run anything through a build tool.
The harness does not make these files read-only. Instead the orchestrator lists every change to such files separately
in its final report (see `.claude/agents/orchestrator.md`), and you review that list before you trust the build.

**Other:**

- The edit guard covers Edit and Write only. Read is not limited to the harness root.
- `CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS` cannot be set per server: it applies to every MCP server in sessions of this
  project.
- The commit gate has its own limits, see [docs/kmp_mcp.md](docs/kmp_mcp.md#limits).

## Shared machine state

The harnesses of this series can live side by side, but they share `~/.m2`: `propagate` publishes `shared-android:1.0`
and `shared-jvm:1.0` to mavenLocal, replacing what another harness published. Propagate again in a harness before you
rely on its Android or desktop build. Xcode derived data is not shared: it lives in `.build/ios-dd` inside the root.

## License

MIT, see [LICENSE](LICENSE).
