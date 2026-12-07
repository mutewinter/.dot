# Installation

Inside the Instrument repo, `chrome-devtools-mcp` is a dev dependency: use the studio-chrome-devtools skill's `cdt` wrapper, or `pnpm exec chrome-devtools`.

Elsewhere, install it globally, matching the repo's version:

```sh
pnpm add -g chrome-devtools-mcp@1.14.0
chrome-devtools status
```

After an upgrade the running daemon keeps its old version: `chrome-devtools stop`, and the next command starts the new one.
