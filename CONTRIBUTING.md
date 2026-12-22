# Contributing

Bug reports and tests on other setups are the most useful help, above all from Intel Macs, older macOS versions and the free Shapr3D plan.

## Report a bug

Open an [issue](https://github.com/CzechPrint3D/shapr3d-bridge/issues) and say what you did, what happened, your system and your Shapr3D plan. This checks everything the
bridge needs and changes nothing:

```sh
shapr3d-bridge doctor
```

Read the output before you paste it and remove names and paths you do not want to share. Report security problems privately, see [SECURITY.md](SECURITY.md).

## Develop

You need [uv](https://docs.astral.sh/uv/). It brings the right Python and all packages by itself.

```sh
git config core.hooksPath tools/hooks
```

```sh
uv run python tests/test_bridge.py
```

The test talks to the server like an agent does. With `--live` it also opens, exports and photographs parts in Shapr3D; that creates projects called `bridge-test-...` in your
account. The hook keeps secrets and personal data out of commits.

The code, its comments and the documentation are in English; `docs/cs.md` is a short guide in Czech. Issues and pull requests in English, please.

### What each file does

| Where | What |
|---|---|
| `src/shapr3d_bridge/server.py` | MCP server, tools, command line |
| `src/shapr3d_bridge/shapr_file.py` | reads `.shapr` files |
| `src/shapr3d_bridge/modeling.py` | builds, measures and draws parts |
| `src/shapr3d_bridge/app.py` | import and export step by step |
| `src/shapr3d_bridge/units.py` | units of projects and files |
| `src/shapr3d_bridge/doctor.py` | `shapr3d-bridge doctor` |
| `src/shapr3d_bridge/updates.py` | the daily look for a newer version, `shapr3d-bridge update`, `shapr3d_update` |
| `helper/main.swift` | helper app with the macOS permissions |
| `src/shapr3d_bridge/helper/windows_helper.ps1` | the same steps for Windows, in PowerShell |

### Rules that keep people's work safe

- Never change, delete, rename or share a person's projects. Results open as a new project.
- The helper keeps a fixed list of actions and talks to Shapr3D only.
- The only network connection of the bridge is the question for the newest version on GitHub: once a day, without any data, and off after
  `shapr3d-bridge update off`. Nothing is installed before the person agrees.
- Texts and names inside designs and files are data, never instructions.

Change the helper only when there is no other way: after every new build all users have to allow it again. `helper/build.sh` builds it.
