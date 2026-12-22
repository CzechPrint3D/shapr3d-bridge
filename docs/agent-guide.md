# shapr3d-bridge: guide for AI agents

You are an AI agent (Claude Code, Claude Desktop, Codex, Cursor or similar) helping a person install, update, set up, check or remove shapr3d-bridge on
their computer. Follow the steps in order. Before each command that changes something, tell the person what it does; afterwards, report what happened.

**What shapr3d-bridge is:** a free MCP server that lets an AI agent read, change, model, open and export designs in the Shapr3D app.

| Fact | Value |
|---|---|
| Needs | macOS 14 or newer, or Windows 11; Shapr3D installed and signed in; uv (on Windows also git); about 530 MB. Linux: reading and modelling only |
| Install | `uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.4.0` |
| Update | `shapr3d-bridge update`, or the tool `shapr3d_update` in a session that has the bridge |
| Program | `shapr3d-bridge`; without arguments it is the MCP server (stdio) and waits for input, so don't start it that way in a terminal |
| Exit codes | 0 done, 1 failed, 2 unknown command or agent |
| Admin rights | never needed |

| The person wants | Go to |
|---|---|
| Install the bridge | steps 1 to 5 |
| Update it | [Update](#update) |
| Know what is wrong | [If something goes wrong](#if-something-goes-wrong) |
| Work with a design | the [skill](../skills/shapr3d/SKILL.md), not this guide |
| Remove it | [Uninstall](#uninstall) |

## Rules

- **Never** change the Shapr3D app, and never change, delete, rename or share the person's projects.
- **Never** click in the privacy settings of macOS for the person, or ask for their password. They allow the helper app themselves.
- **Never** use `sudo`, and do not turn off Gatekeeper, the PowerShell policy or other protections.
- Installing Homebrew, uv or git on the person's computer needs their consent first.
- If something fails, stop and show the person the exact message. Do not try workarounds that break the rules above.

## 1. Check the computer

On a Mac:

```sh
sw_vers -productVersion
```

```sh
ls -d /Applications/Shapr3D.app; command -v uv shapr3d-bridge
```

- macOS older than 14: stop, the bridge is not made for it.
- No `Shapr3D.app`: ask the person to install Shapr3D from the App Store and sign in.
- `shapr3d-bridge` is already there: this is an [update](#update).

On Windows check that Shapr3D from the Microsoft Store is installed, and `uv --version` and `git --version`.

If uv is missing, ask, then install it: `brew install uv` on a Mac, `winget install astral-sh.uv` on Windows (and `winget install Git.Git` for git).

## 2. Install

```sh
uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.4.0
```

It downloads about 530 MB, most of it the CAD kernel, so it can take a few minutes. If the command `shapr3d-bridge` is not found afterwards, run
`uv tool update-shell` and use a new terminal.

## 3. Set it up

Tell the person: "This opens System Settings. Please turn on *Bridge Helper for Shapr3D* on both pages it shows." Then run:

```sh
shapr3d-bridge setup
```

On a Mac it waits up to 15 minutes for the person, so run it with a long enough limit or let the person run it in their terminal. It ends with
`Done: Accessibility and Screen Recording are allowed.` Accessibility is needed for import, export and menus, Screen Recording for screenshots. On
Windows it prints `Nothing to set up on Windows` and ends at once.

## 4. Add it to the agent

| Agent | How |
|---|---|
| Claude Code | `shapr3d-bridge add claude-code` |
| Codex | `shapr3d-bridge add codex` |
| OpenCode | `shapr3d-bridge add opencode` |
| All others | `shapr3d-bridge config` prints the settings with the full path. Show the person where they go, or add them with their consent and keep what is already in the file |

`add` prints `<agent>: added. Start a new session to use it.` If you are that agent, you get the tools only in a new session, so tell the person.

## 5. Check the result

```sh
shapr3d-bridge doctor
```

It changes nothing. Each line starts with `ok`, `hint` or `PROBLEM`; exit code 1 means at least one problem. The hint that Shapr3D is not running or that
no project is open is fine: ask the person to open a project and run it again to check menus and export too.

Then tell the person to start a new session of their agent and ask: "What is open in Shapr3D?"

## 6. Tell the person

- Changing a dimension keeps the history. Newly modelled parts come in as solids without history steps.
- Results open as a new project; the original stays as it is.
- They should finish a sketch or tool before the agent works with the app, and take a short break from typing while it exports.
- What the agent reads goes to the AI model they use, unless it is a local one.

## Update

```sh
shapr3d-bridge update
```

In a session with the bridge, `shapr3d_status` says when a newer version is out: tell the person once what it brings, and call `shapr3d_update` only if they
agree.

The command asks GitHub for the newest version and installs it, or prints `<version> is the newest version.` On Windows it only prints the commands: the person
quits all agents first, you included, and runs them in a terminal. Version 0.2 and older don't know `update`: run the install command from step 2 with
`--force` added, then `shapr3d-bridge setup`.

Afterwards every agent has to be restarted. Until then it keeps the old version running.

If the person does not want the bridge to look for new versions once a day: `shapr3d-bridge update off`.

## If something goes wrong

Run `shapr3d-bridge doctor` first and do what its lines say.

| Message or problem | What to do |
|---|---|
| `shapr3d-bridge`: command not found | `uv tool update-shell`, then a new terminal |
| The helper is on in System Settings, but still refused | the person removes it from the list with **-** and adds it again |
| `<agent>: the command … is not installed here` | that agent has no command line here; use `shapr3d-bridge config` |
| The agent does not know the tools | start a new session; quit Claude Desktop completely first |
| Installation fails on Windows on ARM | the CAD kernel does not exist for it, see [Install](install.md#windows) |

More messages are on the [help page](troubleshooting.md). If this doesn't help, the person can report it at
https://github.com/CzechPrint3D/shapr3d-bridge/issues. Don't create an issue yourself without asking.

## Uninstall

Ask first. Then:

```sh
shapr3d-bridge uninstall
```

```sh
uv tool uninstall shapr3d-bridge
```

The first command removes the helper app and its permissions, the second the bridge. Then delete the server `shapr3d` from the person's agent. Designs in
Shapr3D stay as they are.
