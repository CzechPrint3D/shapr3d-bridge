<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="docs/images/header-phone.png">
    <img src="docs/images/header.png" width="100%" alt="shapr3d-bridge: your AI agent works in Shapr3D">
  </picture>
</p>

**shapr3d-bridge is a free, open-source MCP server that lets your AI agent work in [Shapr3D](https://www.shapr3d.com)** on macOS and Windows. The
agent reads the design you have open, changes its dimensions while the history stays editable, models new parts and exports them.

> **Unofficial.** Not made, endorsed or supported by Shapr3D. "Shapr3D" is a trademark of its owner. shapr3d-bridge contains no Shapr3D code
> and does not modify the app.

[Install](docs/install.md) · [Guide](docs/guide.md) · [Tools](docs/tools.md) · [Local AI](docs/local-ai.md) · [Help](docs/troubleshooting.md) · [Security](docs/security.md) · [Česky](docs/cs.md)

Things you can say to your agent:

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
It works for lengths and angles of extrusions, fillets, chamfers, shells and offsets, and for variables. When a step does not work out with the new value,
the agent tells you. [More in the guide](docs/guide.md#change-a-dimension-and-keep-the-history).

## At a glance

| Topic | Facts |
|---|---|
| **What it does** | connects AI agents to Shapr3D: read, change dimensions, model, open, export |
| **Works with** | Claude Code, Claude Desktop, Codex, Cursor, VS Code, OpenCode and every other agent that speaks [MCP](https://modelcontextprotocol.io), also with a [local AI](docs/local-ai.md) |
| **Needs** | macOS 14 or newer, or Windows 11, with [Shapr3D](https://www.shapr3d.com) installed and signed in, and [uv](https://docs.astral.sh/uv/). About 530 MB of space |
| **Install** | [three commands](#quick-start), [an AI agent](#install), or the [Claude Code plugin](docs/install.md#claude-code-plugin) |
| **Price and license** | free, [MIT](LICENSE), no account, no telemetry |
| **Languages** | documentation in English, a [short guide in Czech](docs/cs.md) |
| **For AI agents** | [docs/agent-guide.md](docs/agent-guide.md) to install it and set it up for a person, [SKILL.md](skills/shapr3d/SKILL.md) to work with Shapr3D, [AGENTS.md](AGENTS.md) to work on the code |

## Quick start

You need uv first: `brew install uv` on a Mac, `winget install astral-sh.uv` and `winget install Git.Git` on Windows.

1. **Install** shapr3d-bridge in a terminal:

   ```sh
   uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.4.0
   ```

2. **Set it up.** On a Mac this opens the right pages of System Settings and waits until you allow the helper app. On Windows nothing has to be allowed.

   ```sh
   shapr3d-bridge setup
   ```

3. **Add it to your agent** (`claude-code`, `codex` or `opencode`; [all others](docs/install.md#add-it-to-your-agent)):

   ```sh
   shapr3d-bridge add claude-code
   ```

Start a new session of your agent and ask: *"What is open in Shapr3D?"*

## What it can do

- **Read a design.** History steps with their dimensions, sketches, folders and drawings, from the open project or a `.shapr` file.
- **Change dimensions.** New values for existing history steps and variables. Shapr3D rebuilds the model and the history stays editable.
- **Model parts.** New and changed parts, measured and checked, with a preview before you open them.
- **Work with the app.** Open files, export to 11 formats, take screenshots, undo, switch views.
- **Check itself.** `shapr3d-bridge doctor` looks at everything it needs and says what to do.
- **Update itself** with one command, `shapr3d-bridge update`.

All 15 tools and the commands are on the page [Tools](docs/tools.md).

## Install

The [quick start](#quick-start) is all most people need. [docs/install.md](docs/install.md) has the details for Mac, Windows and Linux, the settings for
every agent, the Claude Code plugin and how to remove the bridge.

**With an AI agent** (Claude Code, Codex, Cursor…), ask it:

> Install shapr3d-bridge on this computer, or update it, and help me set it up. Follow
> https://github.com/CzechPrint3D/shapr3d-bridge/blob/main/docs/agent-guide.md

The [agent guide](docs/agent-guide.md) tells it every step and what it must never touch.

**Update:** when a new version is out, your agent tells you what it brings and installs it if you agree. You can also run `shapr3d-bridge update` yourself.
Then restart your agent. On Windows quit your agents first and run the line it gives you.

**Uninstall:** `shapr3d-bridge uninstall`, then `uv tool uninstall shapr3d-bridge`, and delete the server `shapr3d` from your agent.

## Good to know

- **New geometry has no history.** Parts and features the agent models, such as holes or a bracket, come in as real, editable solids, but without
  history steps: Shapr3D has no interface for creating steps. Dimensions inside sketches cannot be changed yet.
- **Your project is never changed unasked.** Results open as a new project. Only if you say so, a part is added to the open one.
- **Finish your sketch or tool first.** While one is unfinished, the agent does not export or open anything, so it cannot spoil your work.
- **On a Mac, Shapr3D comes forward for about a second when it exports.** The bridge waits for a pause in your typing, so your keys do not end up there. On
  Windows it stays in the background; just do not minimize it.
- **Tested** with Shapr3D 26 (Pro plan) on macOS 27 and Windows 11. The free plan and working offline are not tested. Details are in the
  [guide](docs/guide.md#tested-with). Reports from other setups are welcome.

## FAQ

**Does the history really stay?** Yes, when the agent changes a dimension of an existing step or a variable. Newly modelled parts and features have no
history steps.

**Can it damage my project?** It works on a copy that opens as a new project and leaves the original alone. It cannot delete, rename, share or publish
anything.

**Does it send my designs anywhere?** The bridge itself does not. What your agent reads goes to the AI model you use. With a
[local AI](docs/local-ai.md) it stays with you.

**Does it work with ChatGPT or Gemini?** With every agent that can start a local (stdio) MCP server. `shapr3d-bridge config` prints the settings.

**Does Shapr3D have an official MCP server?** Not yet. Shapr3D has [announced one](https://discourse.shapr3d.com/t/43011) for early 2027.

**Is there a version for iPad or Linux?** It cannot control Shapr3D on an iPad. On Linux, where Shapr3D does not exist, reading `.shapr` files, modelling
and measuring work.

**What does it cost?** Nothing. It is open source under the MIT license.

## Security and privacy

- **The bridge sends nothing about you or your designs.** No telemetry. Its only network connection: once a day it asks GitHub for the number of the newest
  version. `shapr3d-bridge update off` stops that.
- **Your agent can run code.** To model parts it runs Python with your rights and without a sandbox. Keep it asking before it runs, above all with files
  from strangers.
- **On a Mac only the small helper app gets permissions**, not your agent. It talks to Shapr3D only and has a fixed list of actions. On Windows no
  permission and no administrator rights are needed.

What this protects you from, and what remains, is on the [security page](docs/security.md). Found a security problem? See [SECURITY.md](SECURITY.md).

## Troubleshooting

Let the bridge check itself first. It changes nothing and says what to do:

```sh
shapr3d-bridge doctor
```

The most common messages and their solutions are on the [help page](docs/troubleshooting.md). Something else? Attach the output of `doctor` to an
[issue](https://github.com/CzechPrint3D/shapr3d-bridge/issues), without the names and designs you don't want to share.

## Development

Python, with a small helper in Swift for the Mac and in PowerShell for Windows. How to test, what each file does and what to keep in mind are in
[CONTRIBUTING.md](CONTRIBUTING.md), a short version for AI agents in [AGENTS.md](AGENTS.md).

## License

Made by [Czech Print 3D](https://www.czechprint3d.cz/?lang=en). [MIT](LICENSE). Changes: [CHANGELOG.md](CHANGELOG.md). Parts by others:
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
