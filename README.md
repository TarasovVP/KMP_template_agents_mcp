# KMP agents, v2: through MCP

Work in progress: v2 of [KMP_template_agents](https://github.com/TarasovVP/KMP_template_agents), where the agents act
through an MCP server instead of Bash.

The server is here: [kmp_tools](docs/kmp_tools.md), typed tools per role, one error format for four toolchains and a
commit gate enforced by code. The agents do not use it yet: they are still v1's, with Bash restricted by hooks, and they
keep working through thin wrappers in `scripts/`.

Other differences from v1:

- nothing assumes `~/kmp-agents`: the harness root is derived from the location of the scripts
  ([scripts/root.sh](scripts/root.sh)); `KMP_AGENTS_ROOT` overrides it for the build scripts, never for the hooks;
- Xcode derived data lives in `.build/ios-dd` inside the root, not in `/tmp`;
- the build, propagate and smoke scripts moved into the package ([kmp_tools/scripts](kmp_tools/scripts)), and the
  build commands of `build-all.sh` into [kmp_tools/core.py](kmp_tools/core.py).

## Requirements

macOS, Xcode, JDK 17, Maven, Node 18+, Android SDK, Claude Code, Python 3.10+ with [uv](https://docs.astral.sh/uv/)
(checked with Python 3.12, uv 0.13.10 and `mcp` 2.3.0). (`jq` is used by the hooks when installed; otherwise `node` is.)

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
skips directories that already exist. The Android SDK is found through `ANDROID_HOME` (or `local.properties` in the shared
and Android projects).

## Run

From the harness root:

```
claude --agent orchestrator
```

Tests of `kmp_tools` (no Xcode, Gradle, Maven or npm needed): `uv run pytest`.
Tests of the guard hooks (need the cloned projects): `scripts/hooks/test-guards.sh`.

The MCP server on its own: `uv run kmp-tools serve --root . --role ios` (it speaks MCP on stdin/stdout).
See [docs/kmp_tools.md](docs/kmp_tools.md).

## Shared machine state

The harnesses of this series can live side by side, but they share `~/.m2`: `propagate.sh` publishes
`shared-android:1.0` and `shared-jvm:1.0` to mavenLocal, replacing what another harness published.
Propagate again in a harness before you rely on its Android or desktop build.

## License

MIT, see [LICENSE](LICENSE).
