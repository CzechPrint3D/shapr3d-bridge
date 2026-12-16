# shapr3d-bridge

Connect your AI agent to [Shapr3D](https://www.shapr3d.com) on macOS. An MCP server for Claude, Codex, Cursor, VS Code and every other
client that speaks the [Model Context Protocol](https://modelcontextprotocol.io).

> **Unofficial.** Not made, endorsed or supported by Shapr3D. "Shapr3D" is a trademark of its owner. The bridge contains no Shapr3D code and does
> not modify the app. The names of operation parameters were recovered for interoperability by the project credited below. Shapr3D has announced an [official MCP server](https://discourse.shapr3d.com/t/43011) for early 2027; once it is out, use that one.

![Preview of a part made through the bridge](docs/preview.png)

## What it can do

- **Read designs**: history steps with their dimensions, sketches with every curve, folders, drawings. From a `.shapr` file or from the project you
  have open.
- **Create and change parts**: the agent writes a [build123d](https://build123d.readthedocs.io) script, the bridge checks and measures the result,
  shows a preview and saves a STEP file.
- **Work with the app**: open files (and confirm the import dialog), export the open project, take a screenshot, undo, change the view.

Things to ask for:

- "Read the project I have open in Shapr3D. Which fillets does it use?"
- "Export the open project and add four M3 clearance holes to the base plate, 5 mm from the edges."
- "Design a wall bracket for a 40 mm pipe and open it in Shapr3D."

**What it cannot do:** sketch or model inside Shapr3D. Parts from the bridge are real, editable solids, but without history steps, because STEP does not
carry them.

## Install

You need macOS 14 or newer, Shapr3D, and [uv](https://docs.astral.sh/uv/) (`brew install uv`). uv brings the right Python by itself. The
installation takes about 530 MB, most of it is the CAD kernel.

```sh
uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.1.0
```

If the command is not found afterwards, run `uv tool update-shell` and open a new terminal.

```sh
shapr3d-bridge setup
```

The setup puts a small helper app into `~/Applications` and waits until you allow it two things in **System Settings > Privacy & Security**:

| Permission | What for |
|---|---|
| Accessibility | confirming the import dialog, export, menus |
| Screen Recording | screenshots of the Shapr3D window (optional) |

The setup opens the right pages for you. On newer versions of macOS the Accessibility page can have a different title.

Then add the server to your agent. This prints the exact commands and snippets with the right path:

```sh
shapr3d-bridge config
```

For Claude Code it is `claude mcp add shapr3d -s user -- ~/.local/bin/shapr3d-bridge`. Start a new session afterwards.

### As a Claude Code plugin

The plugin adds the server and a skill with the recommended way of working. It needs uv as well.

```sh
claude plugin marketplace add CzechPrint3D/shapr3d-bridge
```

```sh
claude plugin install shapr3d@shapr3d-bridge
```

Then ask Claude to "set up the Shapr3D bridge".

## Tools

| Tool | What it does |
|---|---|
| `shapr3d_status`, `shapr3d_setup` | what works and what is missing; install the helper and ask for the permissions |
| `shapr3d_read_design`, `shapr3d_design_details` | overview of a `.shapr` file; all parameters of a step or all curves of a sketch |
| `shapr3d_read_open_project` | the same for the project that is open in the app |
| `shapr3d_create_part` | create or change a part with a build123d script; always writes a STEP, optionally STL, 3MF or BREP |
| `shapr3d_measure`, `shapr3d_preview` | bodies, volume, size, holes; a picture without opening the app |
| `shapr3d_open` | open a file in Shapr3D, as a new project unless told otherwise |
| `shapr3d_export` | open project to STEP, .shapr, STL, 3MF, IGES, Parasolid, OBJ, GLB, USDZ, SVG, PDF |
| `shapr3d_screenshot`, `shapr3d_labels`, `shapr3d_menu` | see the window; undo, redo, close the project, change the view |

## Good to know

- **Focus.** Shapr3D disables its menus in the background. For an export or a menu action it comes forward for about a second, then your app is back.
  Import and screenshots stay in the background.
- **Language.** The helper reads the button names from Shapr3D's own translations, so the app can run in any of its languages.
- **The `.shapr` format is not documented** and can change with any update. Tested with schemas 86005 (2023) to 343000 (Shapr3D 26.230).
- **Tested so far** with Shapr3D 26.230 (Pro plan) on an Apple silicon Mac with macOS 27, in English, German and Japanese, with projects of up to 300
  bodies. Imports tried: STEP, STL, 3MF, IGES, Parasolid, DXF, .shapr. Reports from other setups are welcome, especially Intel Macs and the free plan.
- JT export is left out, it needs the Enterprise plan. Which formats work depends on your plan.

## Security and privacy

- **The bridge sends nothing anywhere.** It has no telemetry and opens no network connection. What your agent reads through it (designs, screenshots,
  labels, names) goes to the AI model you use.
- **`shapr3d_create_part` runs Python code** written by your agent, with your rights and without a sandbox. Treat it like a terminal: keep your client
  asking before it runs, above all when the agent works with files from strangers. Texts in a design can try to talk an agent into something.
- **An export passes through the folder Shapr3D used last.** The system save panel decides that, so for a moment a copy can be in Downloads, iCloud Drive
  or a shared folder before the bridge moves it. This also applies to reading the open project. If something fails, the error names the file that stayed.
- **Only the helper app holds the macOS permissions**, not your agent or terminal. It talks to Shapr3D only, has a fixed list of actions (top of
  [`helper/main.swift`](helper/main.swift)) and cannot delete, share, publish or rename. It is signed with the hardened runtime, so other programs
  cannot load code into it and borrow its permissions.
- **What remains:** any program that already runs under your account can start the helper, and so see the Shapr3D window or export the open project. If
  that is too much for you, leave Screen Recording off, or remove the helper with `shapr3d-bridge uninstall` when you do not need it.
- **The helper comes prebuilt**, but you do not have to trust the binary. `helper/build.sh` builds it from source and prints its SHA-256; with the same
  Xcode (6.4.4 of the Swift compiler for this version) the result is identical to the file in the repository.

Found a security problem? See [SECURITY.md](SECURITY.md).

## Troubleshooting

| Problem | Solution |
|---|---|
| The helper is on in System Settings, but is refused | macOS ties the permission to one build. Remove the helper with **-** and add it again, or run `shapr3d-bridge setup`. |
| The helper is not in the list | Drag it in from the Finder window that the setup opens, or click **+**, press Shift+Cmd+G, enter `~/Applications` and pick *Bridge Helper for Shapr3D*. It is the Applications folder in your **home folder**, not the main one. |
| "the file was not found" after an export | Allow your agent or terminal to read Downloads, Desktop and Documents (Privacy & Security > Files and Folders). |
| Claude Desktop does not find the command | Use the full path printed by `shapr3d-bridge config`. |
| Something else | `shapr3d-bridge status` shows what works. |

Remove everything with `shapr3d-bridge uninstall`, then `uv tool uninstall shapr3d-bridge`, and delete the server from your agent.

Reading `.shapr` files, modelling and measuring do not need macOS. Controlling the app does; Windows is not supported yet.

## Development

```sh
git config core.hooksPath tools/hooks
```

```sh
uv run python tests/test_bridge.py --live
```

Without `--live` the test does not touch the app. With it, projects called `bridge-test-...` appear in your account. The helper is prebuilt, because
every new build needs the permissions again; `helper/build.sh` builds it from source (Xcode command line tools). The hook in `tools/hooks` keeps secrets
and personal data out of commits.

Bug reports and tests on other setups are welcome in the [issues](https://github.com/CzechPrint3D/shapr3d-bridge/issues). Please do not attach designs
you do not want to make public.

## License

Made by [Czech Print 3D](https://www.czechprint3d.cz). [MIT](LICENSE). Parameter names and the first notes on the file format come from
[unfernandito/shapr3d-mcp](https://github.com/unfernandito/shapr3d-mcp), see [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
