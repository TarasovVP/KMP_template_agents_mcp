---
name: kmp-web-rules
description: Rules for web-agent. Preloaded into the agent; not for manual use
---

# Rules for working in KMP_template_web

A Vite page. Edit only inside `KMP_template_web` in the harness root.

## Searching
Use `search(pattern, path)` (a Python regex) and `list_files(path, glob)`, then Read; for example `search("getInfo", "KMP_template_web/node_modules/KMP_template_shared-shared")`.
Paths are relative to the harness root and cannot leave it. Build output and `node_modules` are skipped unless the path points inside them.

## Calling shared
`app.js` imports named exports from `'KMP_template_shared-shared'`. Only what shared exports through its `@JsExport` facade is available: check the names with `exported_api(platform="js")` (it reads `node_modules/KMP_template_shared-shared/KMP_template_shared-shared.d.ts`) before using one. If the symbol is missing, put it in `NOT_DONE` for shared-agent.
The package is a symlink to shared's build directory, so `preserveSymlinks` in `vite.config.js` must stay as it is.

## JS dependencies
If shared added a JS dependency, declare it in this project's `package.json` and run `npm_install_web()` (it never runs install scripts).

## Build and smoke
- `build_web()`
- both smoke variants: `smoke_web(mode="browser")` and `smoke_web(mode="node")`. Put their results in `VERIFIED_BY`.

## Tools (instead of commands)
- `build_web()`, `smoke_web(mode)`, `npm_install_web()`.
- `git_status(repo="web")`, `git_diff(repo="web")`: your own changes.
- `contract()`, `exported_api(platform="js", source)`: what shared exports.
There is no shell. A result is `{ok, errors, tail, log_path}`: `errors` has file, line and message; the full output is in `log_path` (Read it).

Skill-canary: SKILL-WEB-MCP-JSZUB3
