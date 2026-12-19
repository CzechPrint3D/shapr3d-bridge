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

Ask your AI agent about the design you have open in [Shapr3D](https://www.shapr3d.com), let it change dimensions while the history stays editable, or have a new
part modelled and opened for you.
Works with Claude, Codex, Cursor, VS Code, OpenCode and every other agent that speaks [MCP](https://modelcontextprotocol.io), and with a
[local AI](docs/local-ai.md) on your own hardware.

> "Read the project I have open. Which fillets does it use?"
>
> "Make the base 8 mm thicker and all outer fillets 3 mm." *The history steps stay.*
>
> "Add four M3 clearance holes to the base plate, 5 mm from the edges."
>
> "Design a wall bracket for a 40 mm pipe and open it in Shapr3D."

## Change dimensions, keep the history

Say *"make the box 34 mm tall and round the corners with 16 mm"*, and the agent changes those numbers right in the history of your design. Shapr3D rebuilds
the model as if you had typed the new values yourself, so every step stays editable and you can go on working as before. The changed design opens as a new
project, your original stays as it is.

<p align="center">
  <img src="docs/images/dimension.png" alt="Before: extrusion 18 mm, fillet 5 mm. After, with the same history steps: extrusion 34 mm, fillet 16 mm" width="640">
</p>

A STEP file carries no history, so a part that comes in through one is a plain solid you can no longer change step by step. Here the history is not lost.
It works for lengths and angles of extrusions, fillets, chamfers, shells and offsets, and for variables. [More in the guide](docs/guide.md#change-a-dimension-and-keep-the-history).

## Quick start

You need [Shapr3D](https://www.shapr3d.com) on a Mac (macOS 14 or newer) or on Windows 11, and [uv](https://docs.astral.sh/uv/): `brew install uv` on a Mac,
`winget install astral-sh.uv` and `winget install Git.Git` on Windows.

**1. Install**

```sh
uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.3.1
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

**Good to know:** new parts and features the agent models, such as holes or a bracket, come in as real, editable solids, but without history steps: Shapr3D
has no interface for creating steps, and dimensions inside sketches cannot be changed yet. Your project is never changed unasked: results open as a new one.

## Unofficial

This project is not made, endorsed or supported by Shapr3D, and "Shapr3D" is a trademark of its owner. It contains no Shapr3D code and does not modify the app.
Shapr3D has announced an [official MCP server](https://discourse.shapr3d.com/t/43011) for early 2027.

Made by [Czech Print 3D](https://www.czechprint3d.cz) · [MIT license](LICENSE) · [Credits](THIRD_PARTY_LICENSES.md) · [Changes](CHANGELOG.md)
