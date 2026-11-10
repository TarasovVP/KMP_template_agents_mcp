# KMP agents, v2: through MCP

Work in progress: v2 of [KMP_template_agents](https://github.com/TarasovVP/KMP_template_agents), where the agents act through an MCP server instead of Bash.

The MCP server is not here yet. At this stage the code is v1 as published, made relocatable: the Claude Code agent team
works with Bash restricted by hooks. The difference from v1 is that nothing assumes `~/kmp-agents`:

- the harness root is derived from the location of the scripts themselves ([scripts/root.sh](scripts/root.sh));
- Xcode derived data lives in `.build/ios-dd` inside the root, not in `/tmp`.

## Requirements

macOS, Xcode, JDK 17, Maven, Node 18+, Android SDK, Claude Code. (`jq` is used by the hooks when installed; otherwise `node` is.)

## Install

```
git clone https://github.com/TarasovVP/KMP_template_agents_mcp.git ~/kmp-agents-mcp
cd ~/kmp-agents-mcp
scripts/clone-projects.sh
npm --prefix KMP_template_web install --ignore-scripts
scripts/build-all.sh --propagate
```

Any other directory works too. `clone-projects.sh` clones the five project repositories inside the harness root and
skips directories that already exist. The Android SDK is found through `ANDROID_HOME` (or `local.properties` in the shared
and Android projects).

## Run

From the harness root:

```
claude --agent orchestrator
```

Tests of the guard hooks (need the cloned projects): `scripts/hooks/test-guards.sh`.

## Shared machine state

The harnesses of this series can live side by side, but they share `~/.m2`: `propagate.sh` publishes
`shared-android:1.0` and `shared-jvm:1.0` to mavenLocal, replacing what another harness published.
Propagate again in a harness before you rely on its Android or desktop build.

## License

MIT, see [LICENSE](LICENSE).
