<p align="center">
  <img src="docs/images/banner.png" alt="shapr3d-bridge: connect your AI agent to Shapr3D on macOS and Windows" width="100%">
</p>

<p align="center">
  <a href="docs/install.md">Install</a> ·
  <a href="docs/guide.md">Guide</a> ·
  <a href="docs/tools.md">Tools</a> ·
  <a href="docs/local-ai.md">Local AI</a> ·
  <a href="docs/troubleshooting.md">Help</a> ·
  <a href="docs/security.md">Security</a> ·
  <a href="docs/cs.md">Česky</a>
</p>

Ask your AI agent about the design you have open in [Shapr3D](https://www.shapr3d.com), let it change a part, or have a new one modelled and opened for you.
Works with Claude, Codex, Cursor, VS Code, OpenCode and every other agent that speaks [MCP](https://modelcontextprotocol.io), and with a
[local AI](docs/local-ai.md) on your own hardware.

> "Read the project I have open. Which fillets does it use?"
>
> "Make the base 8 mm thicker and all outer fillets 3 mm." *The history steps stay.*
>
> "Add four M3 clearance holes to the base plate, 5 mm from the edges."
>
> "Design a wall bracket for a 40 mm pipe and open it in Shapr3D."

## Quick start

You need [Shapr3D](https://www.shapr3d.com) on a Mac (macOS 14 or newer) or on Windows 11, and [uv](https://docs.astral.sh/uv/): `brew install uv` on a Mac,
`winget install astral-sh.uv` and `winget install Git.Git` on Windows.

**1. Install**

```sh
uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.3.0
```

**2. Set it up.** On a Mac this opens the right pages of System Settings and waits until you allow the helper app. On Windows nothing has to be allowed.

```sh
shapr3d-bridge setup
```

**3. Add it to your agent** (`claude-code`, `codex` or `opencode`; [all others](docs/install.md#add-it-to-your-agent))

```sh
shapr3d-bridge add claude-code
```

Start a new session and ask: *"What is open in Shapr3D?"*

Something does not work? `shapr3d-bridge doctor` checks everything and says what to do. New version? `shapr3d-bridge update`.

## What you get

| | What your agent can do |
|---|---|
| **Read** | History steps with their dimensions, sketches, folders and drawings, from the open project or a `.shapr` file |
| **Change dimensions** | New values for existing history steps and variables. Shapr3D rebuilds the model and the history stays editable |
| **Model** | New and changed parts, measured and checked, with a preview before you open them |
| **Work with the app** | Open, export to 11 formats, screenshot, undo, views |

<p align="center">
  <img src="docs/images/dimension.png" alt="Two values of existing history steps change and the part is rebuilt" width="640">
</p>

**Good to know:** changed dimensions keep the history. Newly modelled features and parts come in as real, editable solids without history steps, because Shapr3D has no
interface for creating them. Your project is never changed unasked: results open as a new one.

## Unofficial

This project is not made, endorsed or supported by Shapr3D, and "Shapr3D" is a trademark of its owner. It contains no Shapr3D code and does not modify the app.
Shapr3D has announced an [official MCP server](https://discourse.shapr3d.com/t/43011) for early 2027.

Made by [Czech Print 3D](https://www.czechprint3d.cz) · [MIT license](LICENSE) · [Credits](THIRD_PARTY_LICENSES.md) · [Changes](CHANGELOG.md)
