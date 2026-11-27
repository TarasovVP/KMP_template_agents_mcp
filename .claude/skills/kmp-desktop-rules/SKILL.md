---
name: kmp-desktop-rules
description: Rules for desktop-agent. Preloaded into the agent; not for manual use
---

# Rules for working in KMP_template_desktop

A JavaFX app (Java 17, Maven). The whole UI is in `src/main/java/Main.java`. Edit only inside `KMP_template_desktop` in the harness root.

## Searching
Use `search(pattern, path)` (a Python regex) and `list_files(path, glob)`, then Read; for example `search("SystemInfo", "KMP_template_desktop/src")`.
Paths are relative to the harness root and cannot leave it. Build output and `node_modules` are skipped unless the path points inside them.

## Calling shared
Shared comes from mavenLocal (`~/.m2`) as `shared-jvm:1.0`; only the orchestrator publishes it. A Kotlin class is used from Java as a normal class: `new SystemInfo().getXxx()` (import `com.tarasovvp.kmptemplate.SystemInfo`).
Rely only on the shared API that already exists; if you need a symbol shared does not have, put it in `NOT_DONE` for shared-agent.

## Do not touch
The JavaFX platform `mac-aarch64` (`javafx.platform` in `pom.xml`) is set on purpose.

## Build and smoke
- `build_desktop()` compiles with Maven, offline.
- `smoke_desktop()` after the build: it calls every public no-argument `String` method of `SystemInfo` and prints each value; none may throw or return an empty string, and `getDeviceModel()` must start with "Desktop (". Put its result in `VERIFIED_BY`.

## Tools (instead of commands)
- `build_desktop()`, then `smoke_desktop()`.
- `git_status(repo="desktop")`, `git_diff(repo="desktop")`: your own changes.
- `contract()`, `exported_api(platform, source)`: what shared exports.
There is no shell. A result is `{ok, errors, tail, log_path}`: `errors` has file, line and message; the full output is in `log_path` (Read it).

Skill-canary: SKILL-DESKTOP-MCP-YVTWW9
