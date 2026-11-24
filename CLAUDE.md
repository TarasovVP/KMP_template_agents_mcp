# KMP agents harness (v2: through MCP)

Five independent git repositories. `KMP_template_shared` is the KMP module; the other four are native consumers.
The harness root (the directory with this file) is itself a repository too (the harness: `kmp_mcp/`, `scripts/`, `.claude/`, `.mcp.json`, `logs/`).

| Directory | What it is | Build |
|---|---|---|
| `KMP_template_shared` | KMP module `:shared`: Kotlin 2.2.0, targets android/ios/jvm/js. The only source of the contract. | Gradle |
| `KMP_template_android` | Android app (Compose) | Gradle |
| `KMP_template_desktop` | JavaFX app, Java 17 | Maven |
| `KMP_template_ios` | SwiftUI app | Xcode |
| `KMP_template_web` | Vite page | npm |

## Contract and expect/actual
The current public API is whatever shared exports (its source is `KMP_template_shared/shared/src/commonMain`); no list is kept here. Check it with the `exported_api` tool: `exported_api(platform="swift")` reads the Swift header, `exported_api(platform="js")` the JS `.d.ts`.
Platform parts are wired through `expect fun getPlatform()` with `actual` in `androidMain`, `iosMain`, `jvmMain`, `jsMain`.
Each consumer calls shared from a single place (`MainActivity.kt`, `Main.java`, `ContentView.swift`, `app.js`).

## How shared reaches the platforms
- android, desktop: via `~/.m2` (mavenLocal): `shared-android:1.0`, `shared-jvm:1.0`.
- ios: a prebuilt `shared.xcframework` in `KMP_template_ios/Packages/KMPTemplate`, attached as a local SPM package. shared supports CocoaPods through its podspec for external consumers; KMP_template_ios connects shared via SPM; do not touch the podspec or the `cocoapods` block without a separate task.
- web: the `shared/build/dist/js/productionLibrary` directory is symlinked into `node_modules`; the distribution's JS dependencies must be declared in web's `package.json`.

All of this is laid out by the `propagate()` tool, which only the orchestrator has.

## Roles and workflow
1. `orchestrator` - breaks the task down, drives the process, runs `propagate()` and `build_all()`, verifies reports and commits. Does not edit code.
2. `shared-agent` - edits only `KMP_template_shared`.
3. `ios-agent` - edits only `KMP_template_ios` (sonnet).
4. `android-agent` - edits only `KMP_template_android` (sonnet).
5. `desktop-agent` - edits only `KMP_template_desktop` (haiku).
6. `web-agent` - edits only `KMP_template_web` (haiku).
Order: orchestrator -> shared-agent (only if the contract changes) -> `propagate()` (only then) -> platform agents (in parallel when independent) -> `build_all()` -> verify reports against `git_diff` and `build_all` -> commits.
If a task does not change shared, shared-agent and `propagate()` are skipped.
An agent that needs an edit outside its directory does not work around the restriction; it writes the edit into `NOT_DONE` of its report.

## No shell
No agent has Bash. They act through the tools of the `kmp` MCP server (`mcp__kmp__*`, see `.mcp.json` and
`docs/kmp_mcp.md`); each agent's `tools:` list is its whitelist. Edit and Write are limited to the agent's own project
by a hook.

| v1 command | v2 tool | Who |
|---|---|---|
| `grep`, `find`, `ls` | `search(pattern, path)`, `list_files(path, glob)`, then Read | everyone |
| `git -C <repo> status` / `diff` | `git_status(repo)` / `git_diff(repo)` | everyone |
| `cat logs/contract.txt` | `contract()` | everyone |
| reading `shared.h` or the `.d.ts` | `exported_api(platform, source)` | everyone |
| `gradlew -p KMP_template_shared ...` | `build_shared(task)` | shared |
| `gradlew -p KMP_template_android ...` | `build_android(target)` | android |
| `xcodebuild ... build` | `build_ios()` | ios |
| `mvn -o -q compile` | `build_desktop()` | desktop |
| `scripts/smoke/desktop-smoke.sh` | `smoke_desktop()` | desktop |
| `npm run build` | `build_web()` | web |
| `npm install --ignore-scripts` | `npm_install_web()` | web |
| `scripts/smoke/web-smoke.sh <mode>` | `smoke_web(mode)` | web, shared |
| `scripts/propagate.sh` | `propagate()` | orchestrator |
| `scripts/build-all.sh` | `build_all()` | orchestrator |
| `git add` + `git commit` | `commit(repo, paths, message)` | orchestrator |

No tool: `scripts/check-propagation.sh`, `scripts/hooks/test-guards.sh`, an iOS Release build, `mvn test`,
`git log`, `git show`, `git restore`, push.

## Orchestrator only
`propagate()`, `build_all()`, `commit()`. Changes under `kmp_mcp`, `scripts`, `.claude` and `.mcp.json` of the harness
root are made by the user, not by the agents.
