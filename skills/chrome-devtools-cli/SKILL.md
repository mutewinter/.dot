---
name: chrome-devtools-cli
description: Chrome performance traces, Lighthouse audits and heap snapshots through the chrome-devtools CLI. To open, drive, screenshot or check a web page, use agent-browser instead; in the Instrument repo, its studio-chrome-devtools skill drives the app.
---

The `chrome-devtools` CLI (from `chrome-devtools-mcp`) is for what agent-browser does not do: performance traces, Lighthouse and heap snapshots. Driving a page, snapshots, clicks, screenshots and layout checks go through `agent-browser` (`agent-browser skills get core` prints its guide). In the Instrument repo, use its `cdt` wrapper from the studio-chrome-devtools skill, which finds the app's port.

Documented against 1.14.0. `chrome-devtools <tool> --help` gives the exact signature when one here disagrees. First use: [references/installation.md](references/installation.md).

## How it runs

- A daemon starts on the first command and keeps its state (selected page, a trace being recorded). `start` restarts it and drops that state, so run `start` only to attach elsewhere: `chrome-devtools start --browserUrl http://127.0.0.1:<port>`.
- A tool that acts on a page takes the page id from `list_pages` as its first argument; `evaluate_script` takes it as `--pageId`.
- Every tool category is on by default. Set `CHROME_DEVTOOLS_MCP_NO_UPDATE_CHECKS=1` and `CHROME_DEVTOOLS_MCP_NO_USAGE_STATISTICS=1` for output without banners.
- File paths are confined to the temp directory unless `start` gets `--allowUnrestrictedPaths`.

```bash
chrome-devtools list_pages
chrome-devtools new_page "https://example.com"
chrome-devtools navigate_page 1 --url "https://example.com"
chrome-devtools emulate 1 --cpuThrottlingRate 4 --networkConditions "Slow 3G"
```

## Performance

`--reload` and `--autoStop` default to true: navigate to the page first, and the trace reloads it and prints its insights. For an interaction, record without a reload, act, then stop with a file; the insights are built around navigations, so the raw trace is the result.

```bash
chrome-devtools performance_start_trace 1                                  # page load
chrome-devtools performance_analyze_insight 1 "<insightSetId>" "LCPBreakdown"
chrome-devtools performance_start_trace 1 --reload false --autoStop false  # interaction
chrome-devtools performance_stop_trace 1 --filePath /abs/trace.json.gz
```

## Lighthouse

```bash
chrome-devtools lighthouse_audit 1 --mode navigation --device mobile --outputDirPath /abs/out
chrome-devtools lighthouse_audit 1 --mode snapshot      # current state, no reload
```

## Memory

```bash
chrome-devtools take_heapsnapshot 1 /abs/base.heapsnapshot
chrome-devtools take_heapsnapshot 1 /abs/now.heapsnapshot
chrome-devtools compare_heapsnapshots /abs/base.heapsnapshot /abs/now.heapsnapshot
chrome-devtools compare_heapsnapshots /abs/base.heapsnapshot /abs/now.heapsnapshot --classIndex 3
chrome-devtools get_heapsnapshot_class_nodes /abs/now.heapsnapshot <classId>
chrome-devtools get_heapsnapshot_retaining_paths /abs/now.heapsnapshot <nodeId> --maxDepth 5
chrome-devtools close_heapsnapshot /abs/now.heapsnapshot
```

Leak workflow: a baseline snapshot, exercise the flow, a second snapshot, `compare_heapsnapshots` for the class that grew, `get_heapsnapshot_class_nodes` for an instance id, then `get_heapsnapshot_retaining_paths` for what holds it. `close_heapsnapshot` when done, since loaded snapshots stay in memory. The `get_heapsnapshot_*` tools read a saved file and need no browser.
