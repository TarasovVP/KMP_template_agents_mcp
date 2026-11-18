---
name: kmp-android-rules
description: Rules for android-agent. Preloaded into the agent; not for manual use
---

# Rules for working in KMP_template_android

A Jetpack Compose app. Edit only inside `KMP_template_android` in the harness root.

## Searching
Use `search(pattern, path)` (a Python regex) and `list_files(path, glob)`, then Read; for example `search("SystemInfo", "KMP_template_android/app/src")`.
Paths are relative to the harness root and cannot leave it. Build output and `node_modules` are skipped unless the path points inside them.

## Where shared is called
Shared is used from one place: `app/src/main/java/com/vnteam/kmp_template_android/MainActivity.kt` (`SystemInfo().getInfo()`).
Rely only on the shared API that already exists; if you need a symbol shared does not have, put it in `NOT_DONE` for shared-agent.

## How shared arrives
From mavenLocal (`~/.m2`): `shared-android:1.0`. Only the orchestrator publishes it, with `propagate()`; you cannot publish.

## Build and tests
Debug only: `build_android(target="assemble")` builds the app, `build_android(target="test")` runs the debug unit tests. Run both.

## Known warning
The `jvmTarget` warning during the build is known. Do not touch it without a separate task.

## Tools (instead of commands)
- `build_android(target)`: `assemble` or `test`.
- `git_status(repo="android")`, `git_diff(repo="android")`: your own changes.
- `contract()`, `exported_api(platform, source)`: what shared exports.
There is no shell. A result is `{ok, errors, tail, log_path}`: `errors` has file, line and message; the full output is in `log_path` (Read it).

Skill-canary: SKILL-ANDROID-MCP-YZA9U1
