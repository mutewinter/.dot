# herdr-restart-agents

A copy of [aliaksandr-haurylau-godel/herdr-restart-agents](https://github.com/aliaksandr-haurylau-godel/herdr-restart-agents) at 81e2c99, with one addition: a Claude chat resumes under the account (`CLAUDE_CONFIG_DIR`) it was running on.

A Herdr plugin that restarts coding agents in their panes and resumes the same session.

## Actions

- `restart-agents.restart-current` restarts the agent in the focused pane.
- `restart-agents.restart-all` opens a selection window, then restarts the selected agents. Agents in the `working` or `blocked` state are skipped.
- `restart-agents.restart-current-update` does the same as `restart-current`, but updates the agent before resuming it.
- `restart-agents.restart-all-update` does the same as `restart-all` (with the same selection window), but updates the agents before resuming them.

For each pane the plugin reads the agent's launch command and session id, asks the agent to exit, waits until the pane is back at the shell, then runs the same command with the agent's resume flag. Any session-selecting flags in the old command (`--resume`, `-r`, `--continue`, `-c`, `--session`, `--conversation`, `--session-id`) are dropped first; other flags such as `-n <name>` are kept.

## Selection window

`restart-all` and `restart-all-update` open a list of all agents (workspace / tab, agent kind, status). All agents that are not `working` or `blocked` are marked `[x]` at the start. Commands at the prompt:

- numbers or ranges (`1 3 5-7`) toggle those agents;
- `a` selects all, `n` clears the selection;
- `t` leaves only the agents of the current tab, `w` only those of the current workspace;
- Enter starts the restart, `q` cancels.

## Restart with update

After the agent has exited, the update command of that agent kind runs in the same pane and the plugin waits for it to finish. Then the agent is resumed. If the update fails, the old version is resumed and the result line shows the error; the command output stays in the pane.

`restart-all-update` stops all agents first, runs the update once per agent kind (in the first pane of that kind), then resumes every pane. This avoids parallel updates of the same program.

| Agent | Update command |
|---|---|
| Claude Code | `claude update` |
| Antigravity | `agy update` |
| OpenCode | `opencode upgrade` |
| Hermes | `hermes update --yes` |
| Codex, Cursor, Grok | not supported: restarted without an update, and the result line says so |

## Install

```sh
herdr plugin install aliaksandr-haurylau-godel/herdr-restart-agents
```

## Key bindings

Add to `config.toml`, then run `herdr server reload-config`:

```toml
[[keys.command]]
key = "prefix+r"
type = "plugin_action"
command = "restart-agents.restart-current"
description = "restart agent in focused pane"

[[keys.command]]
key = "prefix+shift+r"
type = "plugin_action"
command = "restart-agents.restart-all"
description = "restart all agents"
```

Check that these keys are not already used in your config.

## Supported agents

| Agent | Resume command | Exit |
|---|---|---|
| Claude Code (`claude`) | `--resume <id>` | `/exit` |
| Antigravity (`agy`) | `--conversation <id>` | Ctrl+C twice |
| OpenCode (`opencode`) | `--session <id>` | Ctrl+C twice |
| Codex | `codex resume <id>` | Ctrl+C twice |
| Cursor, Grok, Hermes | `--resume <id>` | Ctrl+C twice |

## Limitations

- Tested on Claude Code (including sessions started with `--session-id`), Antigravity and OpenCode. The other agents in the table were not tested.
- `restart-all` as a whole and its selection window inside Herdr were not tested, and neither were the key bindings above. The selection commands were run with simulated input outside Herdr; the per-pane restart that both actions share was tested.
- The update variants were tested on Claude Code in a single pane: successful update, failed update (old version resumed) and an agent kind without an update command. Not tested: `restart-all-update` with several panes, the plugin actions themselves, and the update commands of Antigravity, OpenCode and Hermes (taken from their `--help`).
- After a restart, an agent name set with `herdr agent start` is lost; address the agent by pane id.
- Agents in the `working` or `blocked` state are skipped by `restart-all`.

## License

MIT
