---
name: kmp-ios-rules
description: Rules for ios-agent. Preloaded into the agent; not for manual use
---

# Rules for working in KMP_template_ios

A SwiftUI app. shared is used as `import shared` (`SystemInfo().getInfo()` in `ContentView.swift`).
Edit only inside `KMP_template_ios` in the harness root.

## Searching
Use `search(pattern, path)` (a Python regex) and `list_files(path, glob)`, then Read; for example `search("SystemInfo", "KMP_template_ios")`.
Paths are relative to the harness root and cannot leave it. Build output and `node_modules` are skipped unless the path points inside them.

## How shared arrives
The prebuilt binary `Packages/KMPTemplate/shared.xcframework` is attached as a local SPM package (`Package.swift`, `.binaryTarget`). shared supports CocoaPods through its podspec for external consumers; KMP_template_ios connects shared via SPM; do not touch the podspec or the `cocoapods` block without a separate task.
Do not touch `Packages/KMPTemplate/.shared-rev` or the XCFramework itself: the orchestrator updates them with `propagate()`.
Look up the shared API with `exported_api(platform="swift")`, which reads the header (`Packages/KMPTemplate/shared.xcframework/ios-arm64/shared.framework/Headers/shared.h`); if the symbol you need is missing, that is a task for shared-agent - put it in `NOT_DONE`.

## Build
`build_ios()` builds the app for the iOS Simulator (Debug, unsigned, derived data in `.build/ios-dd`). There is no Release build and no test target.

## Tools (instead of commands)
- `build_ios()`.
- `git_status(repo="ios")`, `git_diff(repo="ios")`: your own changes.
- `contract()`, `exported_api(platform="swift", source)`: what shared exports.
There is no shell. A result is `{ok, errors, tail, log_path}`: `errors` has file, line and message; the full output is in `log_path` (Read it).

Skill-canary: SKILL-IOS-MCP-CGN2MI
