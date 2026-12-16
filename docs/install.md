# Install

- [Requirements](#requirements)
- [Install and set up](#install-and-set-up)
- [Add it to your agent](#add-it-to-your-agent)
- [Claude Code plugin](#claude-code-plugin)
- [Update](#update) · [Remove](#remove)

## Requirements

| You need | |
|---|---|
| Mac | macOS 14 or newer, Apple silicon or Intel |
| Shapr3D | from the App Store, signed in |
| uv | [docs.astral.sh/uv](https://docs.astral.sh/uv/), with Homebrew: `brew install uv`. It brings the right Python by itself |
| Space | about 530 MB, most of it is the CAD kernel |

Reading `.shapr` files, modelling and measuring also work on Windows and Linux. Controlling the app does not.

## Install and set up

```sh
uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.2.1
```

If the command `shapr3d-bridge` is not found afterwards, run `uv tool update-shell` and open a new terminal.

```sh
shapr3d-bridge setup
```

The setup puts a small helper app into the Applications folder **in your home folder** and waits until you turn on *Bridge Helper for Shapr3D* in
**System Settings > Privacy & Security**:

| Page | What for |
|---|---|
| Accessibility, on macOS 27 **Device Control and Data Access** | import, export and menus |
| Screen Recording, also called **Screen & System Audio Recording** | screenshots (optional) |

The setup opens both pages for you. If the helper is not in the list, drag it in from the Finder window the
setup opens.

## Add it to your agent

| Agent | How |
|---|---|
| Claude Code | `shapr3d-bridge add claude-code` |
| Codex | `shapr3d-bridge add codex` |
| OpenCode, also with a [local AI](local-ai.md) | `shapr3d-bridge add opencode` |
| Claude Desktop | Settings > Developer > Edit Config, paste the snippet below |
| Cursor | `~/.cursor/mcp.json`, paste the snippet below |
| VS Code | `.vscode/mcp.json`, see `shapr3d-bridge config` |
| Anything else with MCP | a local (stdio) server with the command below, no arguments |

```sh
shapr3d-bridge config
```

prints the snippet with the full path for your computer. It looks like this:

```json
{
  "mcpServers": {
    "shapr3d": { "command": "/Users/you/.local/bin/shapr3d-bridge", "args": [] }
  }
}
```

Start a new session of your agent afterwards.

## Claude Code plugin

Instead of `add` you can install the plugin. It brings the server and a skill with the recommended way of working. Do steps 1 and 2 above first.

```sh
claude plugin marketplace add CzechPrint3D/shapr3d-bridge
```

```sh
claude plugin install shapr3d@shapr3d-bridge
```

For other agents that read skills, copy the folder [`skills/shapr3d`](../skills/shapr3d) to the place where your agent keeps them.

## Update

Install the new version with `uv tool install --force` and the new version number, then run `shapr3d-bridge setup` again. If the helper app changed, it asks
for the permissions once more; the [changes](../CHANGELOG.md) say so.

**Restart your agent afterwards.** Until then it keeps the old version running. Quit Claude Desktop completely; for OpenCode run `opencode service restart`.

## Remove

```sh
shapr3d-bridge uninstall
```

```sh
uv tool uninstall shapr3d-bridge
```

Then delete the server `shapr3d` from your agent.
